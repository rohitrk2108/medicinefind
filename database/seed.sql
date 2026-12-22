-- ============================================================================
-- MedFind: Medicine Availability and Nearby Pharmacy Finder
-- Demonstration Sample Data (Clearly Labelled as Demonstration Records)
-- ============================================================================
-- Demo Credentials:
--   Admin:    admin@medfind.demo               / Admin@123
--   Pharmacy: apollo.indiranagar@medfind.demo  / Pharmacy@123  (Approved)
--   Pharmacy: careplus.hsr@medfind.demo        / Pharmacy@123  (Pending Approval)
--   Customer: aarav.sharma@medfind.demo        / Customer@123
-- ============================================================================

USE medicine_finder_db;

-- 1. Sample Users (Demonstration Accounts)
INSERT INTO users (id, full_name, email, phone, password_hash, address, city, pincode, role, is_active) VALUES
(1, 'Dr. Arvind Rao (Demo Admin)', 'admin@medfind.demo', '9800000001', 'pbkdf2:sha256:1000000$KoQFWokaW9yxHYg2$4a418de5cad2d9901f98295b9e3c4b1674228ec4562b740adb91d72a1b92c21b', 'MedFind HQ, MG Road', 'Bengaluru', '560001', 'admin', 1),
(2, 'Rajesh Kulkarni (Demo Owner)', 'apollo.indiranagar@medfind.demo', '9845011001', 'pbkdf2:sha256:1000000$jdmp8jrG8coDq8a2$09d6b6745b5ed6f3e2d40b5597d3171cde689812d25819fed33fa09acba6e5b4', '100 Feet Road, Indiranagar', 'Bengaluru', '560038', 'pharmacy', 1),
(3, 'Meera Nair (Demo Owner)', 'wellness.koramangala@medfind.demo', '9845011002', 'pbkdf2:sha256:1000000$jdmp8jrG8coDq8a2$09d6b6745b5ed6f3e2d40b5597d3171cde689812d25819fed33fa09acba6e5b4', '80 Feet Road, Koramangala 4th Block', 'Bengaluru', '560034', 'pharmacy', 1),
(4, 'Suresh Iyer (Demo Owner)', 'greencross.jayanagar@medfind.demo', '9845011003', 'pbkdf2:sha256:1000000$jdmp8jrG8coDq8a2$09d6b6745b5ed6f3e2d40b5597d3171cde689812d25819fed33fa09acba6e5b4', '11th Main Road, Jayanagar 4th Block', 'Bengaluru', '560011', 'pharmacy', 1),
(5, 'Ananya Deshmukh (Demo Owner)', 'lifecare.whitefield@medfind.demo', '9845011004', 'pbkdf2:sha256:1000000$jdmp8jrG8coDq8a2$09d6b6745b5ed6f3e2d40b5597d3171cde689812d25819fed33fa09acba6e5b4', 'ITPL Main Road, Whitefield', 'Bengaluru', '560066', 'pharmacy', 1),
(6, 'Vikram Shetty (Demo Owner)', 'citymed.malleshwaram@medfind.demo', '9845011005', 'pbkdf2:sha256:1000000$jdmp8jrG8coDq8a2$09d6b6745b5ed6f3e2d40b5597d3171cde689812d25819fed33fa09acba6e5b4', 'Sampige Road, Malleshwaram', 'Bengaluru', '560003', 'pharmacy', 1),
(7, 'Kavitha Reddy (Demo Owner)', 'careplus.hsr@medfind.demo', '9845011006', 'pbkdf2:sha256:1000000$jdmp8jrG8coDq8a2$09d6b6745b5ed6f3e2d40b5597d3171cde689812d25819fed33fa09acba6e5b4', '27th Main Road, HSR Layout Sector 2', 'Bengaluru', '560102', 'pharmacy', 1),
(8, 'Aarav Sharma (Demo Customer)', 'aarav.sharma@medfind.demo', '9880123456', 'pbkdf2:sha256:1000000$dSiIv6FtzIRRhT41$0831975190cec34b5c8f913b79d14daed7b4a4dd87bedb2116b98c2dd52e2d8b', '12th Main, HAL 2nd Stage, Indiranagar', 'Bengaluru', '560038', 'customer', 1),
(9, 'Priya Menon (Demo Customer)', 'priya.menon@medfind.demo', '9880654321', 'pbkdf2:sha256:1000000$dSiIv6FtzIRRhT41$0831975190cec34b5c8f913b79d14daed7b4a4dd87bedb2116b98c2dd52e2d8b', '6th Block, Koramangala', 'Bengaluru', '560095', 'customer', 1);

-- 2. Sample Pharmacies (6 Demonstration Pharmacies: 5 Approved, 1 Pending Approval)
INSERT INTO pharmacies (id, owner_user_id, pharmacy_name, phone, email, address, city, pincode, latitude, longitude, registration_number, approval_status, is_verified) VALUES
(1, 2, 'MedPlus Care Pharmacy (Demo)', '080-41231001', 'apollo.indiranagar@medfind.demo', 'No. 412, 100 Feet Road, Indiranagar', 'Bengaluru', '560038', 12.978400, 77.640800, 'KA-BLR-DEMO-1001', 'approved', 1),
(2, 3, 'Wellness Forever Medicals (Demo)', '080-41231002', 'wellness.koramangala@medfind.demo', 'No. 88, 80 Feet Road, Koramangala 4th Block', 'Bengaluru', '560034', 12.935200, 77.624500, 'KA-BLR-DEMO-1002', 'approved', 1),
(3, 4, 'GreenCross Health Pharmacy (Demo)', '080-41231003', 'greencross.jayanagar@medfind.demo', 'No. 19, 11th Main Road, Jayanagar 4th Block', 'Bengaluru', '560011', 12.929900, 77.582400, 'KA-BLR-DEMO-1003', 'approved', 1),
(4, 5, 'LifeCare Chemists & Druggists (Demo)', '080-41231004', 'lifecare.whitefield@medfind.demo', 'Plot 24, ITPL Main Road, Whitefield', 'Bengaluru', '560066', 12.969800, 77.750000, 'KA-BLR-DEMO-1004', 'approved', 1),
(5, 6, 'CityMed 24x7 Pharmacy (Demo)', '080-41231005', 'citymed.malleshwaram@medfind.demo', 'No. 104, Sampige Road, Malleshwaram', 'Bengaluru', '560003', 13.003100, 77.564300, 'KA-BLR-DEMO-1005', 'approved', 1),
(6, 7, 'CarePlus Community Pharmacy (Demo)', '080-41231006', 'careplus.hsr@medfind.demo', 'No. 52, 27th Main Road, HSR Layout Sector 2', 'Bengaluru', '560102', 12.912100, 77.644600, 'KA-BLR-DEMO-1006', 'pending', 0);

-- 3. Sample Medicines (15 Demonstration Catalog Records — Neutral Information Only)
INSERT INTO medicines (id, medicine_name, brand_name, generic_name, category, description) VALUES
(1, 'Paracetamol 500mg Tablet', 'Calpol 500', 'Paracetamol', 'Analgesic & Antipyretic', 'Standard 500mg oral tablet listed in general pharmacy catalogs. Demonstration sample record.'),
(2, 'Dolo 650 Tablet', 'Dolo 650', 'Paracetamol 650mg', 'Analgesic & Antipyretic', '650mg paracetamol oral tablet formulation (strip of 15 tablets). Demonstration sample record.'),
(3, 'Cetirizine 10mg Tablet', 'Okacet 10', 'Cetirizine Hydrochloride', 'Antihistamine', '10mg antihistamine tablet commonly stocked in retail pharmacies. Demonstration sample record.'),
(4, 'Amoxicillin 500mg Capsule', 'Mox 500', 'Amoxicillin Trihydrate', 'Antibiotic', '500mg oral capsule dispensed against valid prescription where required. Demonstration sample record.'),
(5, 'Azithromycin 500mg Tablet', 'Azithral 500', 'Azithromycin', 'Antibiotic', '500mg macrolide tablet formulation supplied against valid prescription. Demonstration sample record.'),
(6, 'Metformin 500mg Tablet', 'Glycomet 500', 'Metformin Hydrochloride', 'Antidiabetic', '500mg oral tablet used in regular chronic care supply. Demonstration sample record.'),
(7, 'Atorvastatin 10mg Tablet', 'Atorva 10', 'Atorvastatin Calcium', 'Cardiovascular', '10mg lipid-lowering oral tablet supplied by retail pharmacies. Demonstration sample record.'),
(8, 'Omeprazole 20mg Capsule', 'Omez 20', 'Omeprazole', 'Gastrointestinal', '20mg proton-pump inhibitor capsule formulation. Demonstration sample record.'),
(9, 'Pantoprazole 40mg Tablet', 'Pan 40', 'Pantoprazole Sodium', 'Gastrointestinal', '40mg gastro-resistant tablet formulation. Demonstration sample record.'),
(10, 'Ibuprofen 400mg Tablet', 'Brufen 400', 'Ibuprofen', 'Analgesic & Anti-inflammatory', '400mg NSAID oral tablet formulation. Demonstration sample record.'),
(11, 'Montelukast + Levocetirizine Tablet', 'Montair LC', 'Montelukast 10mg + Levocetirizine 5mg', 'Respiratory & Allergy', 'Combination allergy & respiratory tablet formulation. Demonstration sample record.'),
(12, 'Salbutamol Inhaler 100mcg', 'Asthalin Inhaler', 'Salbutamol', 'Respiratory', 'Metered-dose inhalation aerosol canister (200 doses). Demonstration sample record.'),
(13, 'Oral Rehydration Salts (ORS)', 'Electral Powder', 'WHO ORS Formula', 'Electrolytes & Hydration', '21.8g oral rehydration electrolyte sachet. Demonstration sample record.'),
(14, 'Cholecalciferol 60000 IU Capsule', 'Uprise-D3 60K', 'Vitamin D3', 'Vitamins & Supplements', 'Weekly high-strength Vitamin D3 softgel capsule pack. Demonstration sample record.'),
(15, 'Insulin Glargine 100 IU/ml Pen', 'Lantus SoloStar', 'Insulin Glargine', 'Cold-Chain Biologic', 'Refrigerated prefilled insulin pen. Currently unstocked in sample data to demonstrate unavailable medicine handling.');

-- 4. Sample Pharmacy Inventory (Varied quantities, prices, and freshness timestamps)
--    Notice:
--      qty > 10  => In Stock
--      1..10     => Low Stock
--      0         => Out of Stock
--      stale > 7 days or explicit unconfirmed => Availability Not Confirmed
INSERT INTO pharmacy_inventory (pharmacy_id, medicine_id, quantity, price, last_updated, availability_status) VALUES
-- Pharmacy 1: MedPlus Care Pharmacy (Indiranagar)
(1, 1, 45, 16.50, NOW(), 'In Stock'),
(1, 2, 60, 32.00, NOW(), 'In Stock'),
(1, 3, 28, 19.00, NOW(), 'In Stock'),
(1, 4, 8, 92.00, NOW(), 'Low Stock'),
(1, 5, 18, 118.50, NOW(), 'In Stock'),
(1, 8, 0, 56.00, NOW(), 'Out of Stock'),
(1, 11, 22, 198.00, NOW(), 'In Stock'),
(1, 13, 50, 21.00, NOW(), 'In Stock'),

-- Pharmacy 2: Wellness Forever Medicals (Koramangala)
(2, 1, 22, 15.80, NOW(), 'In Stock'),
(2, 2, 7, 30.50, NOW(), 'Low Stock'),
(2, 3, 35, 18.50, NOW(), 'In Stock'),
(2, 6, 40, 48.00, NOW(), 'In Stock'),
(2, 7, 15, 74.00, NOW(), 'In Stock'),
(2, 9, 9, 145.00, NOW(), 'Low Stock'),
(2, 12, 4, 168.00, NOW(), 'Low Stock'),
(2, 14, 12, 132.00, DATE_SUB(NOW(), INTERVAL 15 DAY), 'Availability Not Confirmed'),

-- Pharmacy 3: GreenCross Health Pharmacy (Jayanagar)
(3, 2, 38, 33.00, NOW(), 'In Stock'),
(3, 4, 25, 88.00, NOW(), 'In Stock'),
(3, 6, 0, 49.00, NOW(), 'Out of Stock'),
(3, 8, 30, 54.00, NOW(), 'In Stock'),
(3, 10, 19, 26.00, NOW(), 'In Stock'),
(3, 13, 6, 20.50, NOW(), 'Low Stock'),

-- Pharmacy 4: LifeCare Chemists & Druggists (Whitefield)
(4, 1, 14, 17.00, DATE_SUB(NOW(), INTERVAL 12 DAY), 'Availability Not Confirmed'),
(4, 2, 52, 31.00, NOW(), 'In Stock'),
(4, 3, 5, 20.00, NOW(), 'Low Stock'),
(4, 5, 16, 121.00, NOW(), 'In Stock'),
(4, 7, 24, 72.50, NOW(), 'In Stock'),
(4, 9, 34, 142.00, NOW(), 'In Stock'),
(4, 14, 20, 129.00, NOW(), 'In Stock'),

-- Pharmacy 5: CityMed 24x7 Pharmacy (Malleshwaram)
(5, 1, 30, 16.00, NOW(), 'In Stock'),
(5, 2, 0, 31.50, NOW(), 'Out of Stock'),
(5, 4, 14, 90.00, NOW(), 'In Stock'),
(5, 10, 8, 25.00, NOW(), 'Low Stock'),
(5, 11, 15, 195.00, NOW(), 'In Stock'),
(5, 12, 11, 165.00, NOW(), 'In Stock');

-- 5. Sample Search History
INSERT INTO search_history (user_id, medicine_id, search_query, searched_at) VALUES
(8, 2, 'Dolo 650', DATE_SUB(NOW(), INTERVAL 2 HOUR)),
(8, 3, 'Cetirizine', DATE_SUB(NOW(), INTERVAL 1 DAY)),
(8, 4, 'Amoxicillin', DATE_SUB(NOW(), INTERVAL 3 DAY)),
(9, 1, 'Paracetamol', DATE_SUB(NOW(), INTERVAL 4 HOUR));

-- 6. Sample Pharmacy Approval Logs
INSERT INTO pharmacy_approval_logs (pharmacy_id, admin_id, action, remarks, created_at) VALUES
(1, 1, 'approved', 'License KA-BLR-DEMO-1001 verified during demonstration setup.', DATE_SUB(NOW(), INTERVAL 30 DAY)),
(1, 1, 'verified', 'Address and contact details confirmed (demo).', DATE_SUB(NOW(), INTERVAL 29 DAY)),
(2, 1, 'approved', 'License KA-BLR-DEMO-1002 verified during demonstration setup.', DATE_SUB(NOW(), INTERVAL 28 DAY)),
(3, 1, 'approved', 'License KA-BLR-DEMO-1003 verified during demonstration setup.', DATE_SUB(NOW(), INTERVAL 25 DAY)),
(4, 1, 'approved', 'License KA-BLR-DEMO-1004 verified during demonstration setup.', DATE_SUB(NOW(), INTERVAL 20 DAY)),
(5, 1, 'approved', 'License KA-BLR-DEMO-1005 verified during demonstration setup.', DATE_SUB(NOW(), INTERVAL 15 DAY));
