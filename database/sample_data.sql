-- StyleLane Sample Data (Zara US Dataset-Inspired Fashion Inventory for Academic Demo)
-- Note: Sample demonstration data only, not official live Zara inventory.

-- Products (15 Unique Fashion Items)
INSERT INTO products (product_code, name, category, section, description, price, stock_quantity, reorder_level, stock_status, image_url, vendor_id, season_tag, is_featured) VALUES
('SL-1001', 'Floral Summer Dress', 'Dresses & Gowns', 'WOMENSWEAR', 'Breezy botanical-print skater summer dress crafted in lightweight cotton-voile with open-back crossover detail.', 79.90, 42, 10, 'In Stock', '/static/images/products/floral-summer-dress.jpg', 3, 'SS26 Riviera', 1),
('SL-1002', 'Elegant Party Gown', 'Dresses & Gowns', 'EVENING', 'Floor-sweeping peach-champagne silk taffeta evening party gown with scalloped lace collar and voluminous pleated skirt.', 249.00, 8, 10, 'Low Stock', '/static/images/products/elegant-party-gown.jpg', 3, 'Atelier Gala', 1),
('SL-1003', 'Casual Denim Jacket', 'Outerwear & Tailoring', 'TRF DENIM', 'Structured classic vintage-wash denim jacket featuring metallic shank buttons, twin chest flap pockets, and crisp topstitching.', 89.90, 34, 10, 'In Stock', '/static/images/products/casual-denim-jacket.jpg', 3, 'Core Denim', 1),
('SL-1004', 'Traditional Anarkali Dress', 'Ethnic & Couture', 'HERITAGE', 'Regal rose-pink georgette Anarkali dress adorned with antique gold zari embroidery and paired with a sheer organza dupatta.', 185.00, 14, 10, 'In Stock', '/static/images/products/traditional-anarkali-dress.jpg', 3, 'Festive Edit', 1),
('SL-1005', 'Women''s Formal Blazer', 'Outerwear & Tailoring', 'TAILORING', 'Sharp single-breasted formal blazer in crisp ivory crepe with contrast piped lapels and tailored cuffs.', 139.00, 6, 10, 'Low Stock', '/static/images/products/womens-formal-blazer.jpg', 3, 'Studio Workwear', 1),
('SL-1006', 'Silk Saree', 'Ethnic & Couture', 'HERITAGE', 'Handloom-inspired Kanjivaram silk saree in deep emerald green with woven maroon and gold zari border.', 219.00, 19, 10, 'In Stock', '/static/images/products/silk-saree.jpg', 3, 'Royal Silk', 1),
('SL-1007', 'Maxi Evening Dress', 'Dresses & Gowns', 'EVENING', 'Fluid floor-length bohemian-luxe chiffon maxi evening dress with bell sleeves and vintage mosaic print.', 169.00, 9, 10, 'Low Stock', '/static/images/products/maxi-evening-dress.jpg', 3, 'Night Luxe', 1),
('SL-1008', 'Crop Top', 'Tops & Shirts', 'WOMENSWEAR', 'Modern square-neck ribbed cotton crop top in ivory with delicate vertical stripes for high-waist styling.', 39.90, 58, 12, 'In Stock', '/static/images/products/crop-top.jpg', 3, 'SS26 Essentials', 1),
('SL-1009', 'Palazzo Set', 'Bottoms & Sets', 'ETHNIC FUSION', 'Contemporary ivory and mauve-pink embroidered tunic paired with wide-leg pleated palazzo trousers in breathable viscose.', 119.00, 27, 10, 'In Stock', '/static/images/products/palazzo-set.jpg', 3, 'Resort Fusion', 1),
('SL-1010', 'Men''s Casual Shirt', 'Tops & Shirts', 'MENSWEAR', 'Tailored men''s relaxed-fit linen-cotton casual shirt in warm sand-beige with mother-of-pearl buttons and spread collar.', 59.90, 46, 12, 'In Stock', '/static/images/products/mens-casual-shirt.jpg', 3, 'Man Linen', 1),
('SL-1011', 'Designer Kurti', 'Ethnic & Couture', 'HERITAGE', 'Ivory Chanderi silk-blend designer kurti accented with pastel blush floral threadwork and delicate scalloped cuffs.', 74.50, 7, 10, 'Low Stock', '/static/images/products/designer-kurti.jpg', 3, 'Artisan Craft', 1),
('SL-1012', 'Wedding Lehenga', 'Ethnic & Couture', 'BRIDAL COUTURE', 'Bridal heritage lehenga choli in blush crimson silk featuring intricate zardozi hand-embroidery and scalloped net dupatta.', 495.00, 4, 6, 'Low Stock', '/static/images/products/wedding-lehenga.jpg', 3, 'Bridal Couture', 1),
('SL-1013', 'Winter Woolen Coat', 'Outerwear & Tailoring', 'OUTERWEAR', 'Double-breasted tailored winter woolen overcoat in oatmeal cashmere-blend with storm flap, horn buttons, and waist tie belt.', 229.00, 22, 10, 'In Stock', '/static/images/products/winter-woolen-coat.jpg', 3, 'FW Atelier', 1),
('SL-1014', 'Women''s Jeans', 'Bottoms & Sets', 'TRF DENIM', 'High-rise straight-leg women''s jeans crafted from low-stretch organic denim in a clean mid-indigo vintage wash.', 69.90, 51, 12, 'In Stock', '/static/images/products/womens-jeans.jpg', 3, 'Core Denim', 1),
('SL-1015', 'Floral Midi Dress', 'Dresses & Gowns', 'WOMENSWEAR', 'Romantic pleated A-line floral midi dress in cream silk-chiffon with dusty rose blossoms and flutter sleeves.', 98.00, 0, 10, 'Out of Stock', '/static/images/products/floral-midi-dress.jpg', 3, 'SS26 Garden', 1);

-- Monthly Sales Metrics (Sample Zara US-Inspired Demo Dataset)
INSERT INTO monthly_sales_metrics (month_label, units_sold, revenue_usd, dataset_source) VALUES
('Jul', 310, 34250.00, 'Sample Zara US-Inspired Demo Dataset'),
('Aug', 345, 38900.00, 'Sample Zara US-Inspired Demo Dataset'),
('Sep', 420, 49120.00, 'Sample Zara US-Inspired Demo Dataset'),
('Oct', 465, 55840.00, 'Sample Zara US-Inspired Demo Dataset'),
('Nov', 590, 74200.00, 'Sample Zara US-Inspired Demo Dataset'),
('Dec', 640, 82450.00, 'Sample Zara US-Inspired Demo Dataset');
