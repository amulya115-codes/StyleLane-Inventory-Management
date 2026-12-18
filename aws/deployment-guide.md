# StyleLane – AWS Cloud Architecture & Deployment Guide

This guide walks through deploying **StyleLane – Fashion Inventory Management System** on Amazon Web Services using production-grade cloud components.

---

## 1. Reference Architecture

```
[ Browser / Client ]
        │
        ▼
[ Amazon API Gateway ] ──(JWT / Cognito Authorizer)──► [ Amazon Cognito User Pool ]
        │
        ▼ (HTTP / Proxy Integration)
[ Amazon EC2 (Ubuntu + Nginx + Gunicorn + Flask) ]
        ├──► [ Amazon RDS MySQL 8.0 ]       (Primary relational store)
        ├──► [ Amazon ElastiCache Redis ]   (Low-latency inventory & analytics cache)
        └──► [ Amazon SNS Topic ]           (Low-stock & out-of-stock notifications)
```

---

## 2. Step-by-Step AWS Provisioning

### Step 1: Amazon RDS (MySQL 8.0)
1. Open **AWS Console → RDS → Create database**.
2. Choose **Standard create → MySQL 8.0**.
3. Set DB instance identifier: `stylelane-rds`, Master username: `stylelane_admin`, and a strong master password.
4. Create initial database name: `stylelane_db`.
5. Place in the same VPC as your EC2 instance and allow inbound TCP port `3306` from the EC2 Security Group only.
6. Run the schema and sample dataset from your EC2 host:
   ```bash
   mysql -h <RDS_ENDPOINT> -u stylelane_admin -p stylelane_db < database/schema.sql
   mysql -h <RDS_ENDPOINT> -u stylelane_admin -p stylelane_db < database/sample_data.sql
   ```

### Step 2: Amazon ElastiCache (Redis)
1. Open **AWS Console → ElastiCache → Redis caches → Create**.
2. Choose cluster mode disabled (`cache.t3.micro` for student/demo tier).
3. Put it in the same VPC and allow inbound TCP port `6379` from the EC2 Security Group.
4. Copy the Primary Endpoint into `REDIS_HOST` in `.env` and set `USE_REDIS=true`.

### Step 3: Amazon SNS (Stock Alerts)
1. Open **AWS Console → Simple Notification Service → Topics → Create topic**.
2. Type: **Standard**, Name: `StyleLaneStockAlerts`.
3. Create an **Email Subscription** pointing to the Store Manager's email and confirm the subscription link.
4. Copy the Topic ARN into `AWS_SNS_TOPIC_ARN` and set `USE_AWS_SNS=true`.

### Step 4: Amazon Cognito (User Pool & Authentication)
1. Open **AWS Console → Cognito → User Pools → Create user pool**.
2. Enable Email sign-in and add a custom attribute `role` (`String`).
3. Create an App Client (`stylelane-web-client`) with `ALLOW_USER_PASSWORD_AUTH` enabled.
4. Copy `User Pool ID` (`COGNITO_USER_POOL_ID`) and `App Client ID` (`COGNITO_CLIENT_ID`) into `.env` and set `USE_AWS_COGNITO=true`.

### Step 5: Amazon EC2 Application Hosting
1. Launch an **Ubuntu 22.04 / 24.04** EC2 instance (`t3.small` or `t3.micro`), attach an IAM Role with `AmazonSNSFullAccess` (scoped to your topic ARN) and `AmazonCognitoPowerUser` (scoped to your pool).
2. Security Group inbound rules: `22 (SSH)` from your IP, `80 (HTTP)` and `443 (HTTPS)` from `0.0.0.0/0`.
3. SSH into EC2 and deploy:
   ```bash
   sudo apt update && sudo apt install -y python3-venv python3-pip nginx
   cd /opt && sudo git clone <your-repo-or-upload-zip> StyleLane
   cd /opt/StyleLane
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   # Edit .env with your RDS, Redis, SNS, Cognito, and SECRET_KEY values
   ```
4. Run with **Gunicorn**:
   ```bash
   gunicorn --workers 3 --bind 127.0.0.1:5000 app:app
   ```
5. Configure **Nginx** reverse proxy (`/etc/nginx/sites-available/stylelane`):
   ```nginx
   server {
       listen 80;
       server_name _;

       location / {
           proxy_pass http://127.0.0.1:5000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       }
   }
   ```

### Step 6: Amazon API Gateway
1. Open **AWS Console → API Gateway → Create API → HTTP API**.
2. Add an integration pointing to your EC2/ALB public endpoint (`http://<EC2_PUBLIC_DNS>/{proxy}`).
3. Configure routes `ANY /{proxy+}` and `GET /health` for health checks.
4. Optionally attach a **Cognito JWT Authorizer** to `/api/*` routes for edge token validation.
