import re
import sys
from decimal import Decimal
from urllib.parse import unquote

from django.db import DatabaseError

from .models import Product

CATEGORY_CATALOG_CONFIG = {
    "Mobiles": {
        "brands": ["Apple", "Samsung", "OnePlus", "Google", "Xiaomi", "Realme", "Motorola", "Oppo"],
        "products": ["Phone 15", "Galaxy S24", "12 Pro", "Pixel 8", "Redmi Note 13", "Narzo 60", "Edge 40", "Reno 11"],
        "specs": ["128GB Storage, 8GB RAM", "256GB Storage, 12GB RAM", "512GB Storage, 16GB RAM", "5G Enabled, Super Retina Display", "108MP Camera, 5000mAh Battery"],
        "images": [
            "https://images.unsplash.com/photo-1598327105666-5b89351aff97?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1580910051074-3eb694886505?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1565630916779-e303be97b6f5?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1605787020600-b9ebd5df1d07?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 9999,
        "max_price": 149999,
    },
    "Laptops": {
        "brands": ["Dell", "HP", "Lenovo", "Apple", "Asus", "Acer", "MSI", "Samsung"],
        "products": ["Inspiron 15", "Pavilion x360", "ThinkPad E14", "MacBook Air M3", "ROG Zephyrus", "Swift Go", "Modern 14", "Galaxy Book4"],
        "specs": ["Intel i5, 8GB RAM, 512GB SSD", "Intel i7, 16GB RAM, 1TB SSD", "AMD Ryzen 5, 16GB RAM", "Apple M3, 8-Core CPU", "Intel Ultra 5, 16GB, OLED Screen"],
        "images": [
            "https://images.unsplash.com/photo-1496181130204-755241524eab?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1603302576837-37561b2e2302?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1588872657578-7efd1f1555ed?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1593642632823-8f785ba67e45?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1522374305904-7422596827c8?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 29999,
        "max_price": 249999,
    },
    "Electronics": {
        "brands": ["Sony", "Bose", "JBL", "Sennheiser", "boAt", "Noise", "Anker", "GoPro"],
        "products": ["Noise Cancelling Headphones", "Portable Bluetooth Speaker", "True Wireless Earbuds", "Soundbar Home Theatre", "4K Action Camera", "Smart AI Assistant", "Dual Port Charger", "Magnetic Power Bank"],
        "specs": ["Active Noise Cancellation", "IPX7 Waterproof, 20H Battery", "Hi-Res Audio, Sweat Resistant", "Bluetooth 5.3, Ultra Bass", "Ultra HD, 60fps Recording"],
        "images": [
            "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1590658268037-6bf12165a8df?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1546435770-a3e426bf472b?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 999,
        "max_price": 39999,
    },
    "Fashion": {
        "brands": ["Zara", "H&M", "Levi's", "Roadster", "Allen Solly", "US Polo Assn", "Tommy Hilfiger", "Jack & Jones"],
        "products": ["Slim Fit Denim Jeans", "Polo Neck Cotton T-Shirt", "Casual Checked Shirt", "Lightweight Hooded Jacket", "Premium Woolen Sweater", "Classic Tailored Blazer", "Elastic Waist Track Pants", "Smart Fit Cotton Chinos"],
        "specs": ["100% Breathable Cotton", "Stretchable Comfortable Fit", "Premium Quality Stitching", "Machine Washable", "Slim Modern Silhouette"],
        "images": [
            "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1492562080023-ab3db95bfbce?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1509631179647-0177331693ae?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 499,
        "max_price": 9999,
    },
    "Footwear": {
        "brands": ["Nike", "Adidas", "Puma", "Reebok", "Skechers", "Bata", "Red Tape", "Woodland"],
        "products": ["Running Sports Shoes", "Classic White Sneakers", "Formal Leather Oxfords", "Cushioned Walking Shoes", "Waterproof Trekking Boots", "Casual Slide Slippers", "Unisex Flip Flops", "Breathable Sports Sandals"],
        "specs": ["High Bounce EVA Sole", "Genuine Leather Finish", "Orthopedic Memory Foam Inner", "Durable All-Terrain Grip", "Lightweight Mesh Fabric"],
        "images": [
            "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1549298916-b41d501d3772?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1603808033192-082d6f74b30d?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1539185441755-769473a23570?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1608231387042-66d1773070a5?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 599,
        "max_price": 15999,
    },
    "Watches": {
        "brands": ["Titan", "Casio", "Fossil", "Seiko", "Fastrack", "Noise", "Apple", "Fossil Q"],
        "products": ["Vintage Digital Watch", "Premium Chronograph Metal Watch", "Minimalist Quartz Watch", "Fitness Smartwatch Series S", "Genuine Leather Strap Watch", "Rugged Waterproof Watch", "Smart Fitness Tracker Band", "Luminous Sports Watch"],
        "specs": ["Japanese Quartz Movement", "Amoled Always-On Display", "Water Resistant up to 50m", "Stainless Steel Mesh Strap", "Heart Rate & SpO2 Tracker"],
        "images": [
            "https://images.unsplash.com/photo-1542496658-e33a6d0d50f6?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1524592094714-0f0654e20314?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1508685096489-7aacd43bd3b1?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1539874754764-5a96559165b0?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 1199,
        "max_price": 49999,
    },
    "Beauty": {
        "brands": ["L'Oreal", "Nivea", "Lakme", "Mamaearth", "Neutrogena", "Maybelline", "Clinique", "Biotique"],
        "products": ["Hydrating Face Wash", "Vitamin C Face Serum", "Deep Nourish Moisturizer", "Sunscreen SPF 50 Pa+++", "Matte Waterproof Lipstick", "Anti-Dandruff Herbal Shampoo", "Organic Tea Tree Hair Oil", "Gentle Exfoliating Scrub"],
        "specs": ["Dermatologically Tested", "Paraben-Free, Organic Extracts", "Suitable for All Skin Types", "Long Lasting 12H Matte Finish", "With Natural Active Ingredients"],
        "images": [
            "https://images.unsplash.com/photo-1556228720-195a672e8a03?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1596462502278-27bfdc403348?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1522335789203-aabd1fc54bc9?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1608248597279-f99d160bfcbc?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1612817288484-6f916006741a?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 149,
        "max_price": 4999,
    },
    "Bags": {
        "brands": ["Wildcraft", "Skybags", "American Tourister", "Samsonite", "Lavie", "Puma", "Safari", "Tommy Hilfiger"],
        "products": ["Multi-Pocket Laptop Backpack", "Premium Leather Tote Handbag", "Compact Sling Crossbody Bag", "Durable Gym Duffle Bag", "Hard Shell Hardside Trolley", "Casual Canvas School Bag", "Slim Laptop Sleeve Case", "Anti-Theft Travel Backpack"],
        "specs": ["Water Resistant Polyester", "Genuine Textured Leather", "TSA Approved Lock System", "Ergonomic Padded Straps", "Heavy Duty Metal Zippers"],
        "images": [
            "https://images.unsplash.com/photo-1547949003-9792a18a2601?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1622560480605-d83c853bc5c3?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 399,
        "max_price": 12999,
    },
    "Home & Kitchen": {
        "brands": ["Prestige", "Hawkins", "Milton", "Pigeon", "Philips", "Cello", "Borosil", "Bajaj"],
        "products": ["Non-Stick Cookware Set", "Hard Anodized Pressure Cooker", "Insulated Stainless Steel Bottle", "Compact Vegetable Chopper", "Electric Dry Iron", "Microwave Safe Glass Bowl Set", "BPA-Free Lunch Box", "Rapid Boil Electric Kettle"],
        "specs": ["High Grade Food Safe Material", "Induction Friendly Base", "Dishwasher Safe Glass", "Energy Efficient Heating Element", "Ergonomic Stay-Cool Handles"],
        "images": [
            "https://images.unsplash.com/photo-1588854337236-6889d631faa8?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1538688525198-9b88f6f53126?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1583847268964-b28dc8f51f92?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1616486338812-3dadae4b4ace?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1505691938895-1758d7feb511?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 249,
        "max_price": 8999,
    },
    "Furniture": {
        "brands": ["Wakefit", "Nilkamal", "Godrej Interio", "Urban Ladder", "Pepperfry", "Green Soul"],
        "products": ["Ergonomic High-Back Office Chair", "3-Seater Premium Fabric Sofa", "Solid Wood Study Desk", "Queen Size Engineering Wood Bed", "4-Seater Glass Dining Table", "2-Door Wardrobe Cabinet", "Comfortable Oversized Bean Bag", "Wall-Mount Floating TV Unit"],
        "specs": ["Termite & Moisture Resistant", "High Density Foam Padding", "Premium Sheesham Wood Finish", "Adjustable Lumbar Support", "DIY Assembly Instruction Manual Included"],
        "images": [
            "https://images.unsplash.com/photo-1592078615290-033ee584e267?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1586023492125-27b2c045efd7?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1540518614846-7eded433c457?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 1499,
        "max_price": 39999,
    },
    "Appliances": {
        "brands": ["Samsung", "LG", "Whirlpool", "IFB", "Philips", "Sony", "Haier", "Godrej"],
        "products": ["Smart Ultra HD 4K LED TV", "Frost-Free Double Door Refrigerator", "Fully Automatic Washing Machine", "Convection Digital Microwave Oven", "HEPA Filter Air Purifier", "Instant Storage Water Heater", "Heavy-Duty Food Processor Mixer", "Cyclonic Vacuum Cleaner System"],
        "specs": ["5-Star Energy Efficiency Rating", "Inverter Motor technology", "Smart App WiFi Connectivity", "Premium Matte Sleek Design", "Comprehensive 2-Year Manufacturer Warranty"],
        "images": [
            "https://images.unsplash.com/photo-1584622650111-993a426fbf0a?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1571175432267-efb901416e8b?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1585338107529-13afc5f02586?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1527689368864-3a821dbccc34?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1574269909862-7e1d70bb8078?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 4999,
        "max_price": 119999,
    },
    "Books": {
        "brands": ["Penguin", "HarperCollins", "Bloomsbury", "Simon & Schuster", "Rupa Publications", "Oxford", "Scholastic", "Pearson"],
        "products": ["The Silent Detective (Mystery)", "Beyond the Horizon (Sci-Fi)", "The Path to Success (Self-Help)", "Data Structures in C++ (Academic)", "A History of Modern Worlds (History)", "Delicious Everyday Recipes (Cookbook)", "Journey of a Visionary (Biography)", "The Magical Realm (Fantasy)"],
        "specs": ["Premium Quality Paperback", "Collector Hardcover Edition", "Translated Worldwide Best Seller", "Revised Latest 2026 Edition", "Illustrative Diagrams Included"],
        "images": [
            "https://images.unsplash.com/photo-1544947950-fa07a98d237f?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1512820790803-83ca734da794?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1543002588-bfa74002ed7e?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1497633762265-9d179a990aa6?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1506880018603-83d5b814b5a6?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 149,
        "max_price": 2499,
    },
    "Gaming": {
        "brands": ["Sony PS5", "Microsoft Xbox", "Nintendo", "Razer", "Logitech G", "Asus ROG", "MSI", "Corsair"],
        "products": ["Wireless Dual Vibration Controller", "RGB Backlit Mechanical Keyboard", "Ultra-Lightweight Optical Gaming Mouse", "Surround Sound Gaming Headset", "Next-Gen Console Stand Charger", "Immersive VR Headset Bundle", "Full Tower PC Cabinet Shell", "Premium Speed Gaming Mousepad"],
        "specs": ["Zero Latency Wireless 2.4Ghz", "Hot-swappable Custom Mechanical Switches", "Up to 26000 DPI Sensor Accuracy", "3D Spatial Audio Driver Engine", "Full Custom RGB Synced lighting"],
        "images": [
            "https://images.unsplash.com/photo-1600861195091-690c92f1d2cc?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1607604276583-eef5d076aa5f?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1538481199705-c710c4e965fc?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1627856013091-fed6e4e30025?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1612287230202-1bf1d85d1bdf?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 899,
        "max_price": 69999,
    },
    "Sports": {
        "brands": ["Decathlon", "Yonex", "Cosco", "Nivia", "Wilson", "Spalding", "Speedo", "Everlast"],
        "products": ["Professional Match Football", "Carbon Fiber Badminton Racquet", "Anti-Slip Workout Yoga Mat", "Hexagonal Iron Dumbbell Set", "Anti-Fog Swimming Goggles Set", "Classic Synthetic Tennis Ball Tube", "Weighted Speed Skipping Rope", "Official Full-Size Basketball"],
        "specs": ["Hand-Stitched Premium PU Outer", "High Tension Braided Strings", "Dual Layer Anti-Tear Foam Mat", "Ergonomic Sweat Resistant Handles", "Leak-Proof Air Retention Bladder"],
        "images": [
            "https://images.unsplash.com/photo-1517649763962-0c623066013b?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1508098682722-e99c43a406b2?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1519766304817-4f37bda74a27?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1541534741688-6078c6bfb5c5?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1530541930197-df16a4a682c4?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 199,
        "max_price": 19999,
    },
    "Automotive": {
        "brands": ["Bosch", "Michelin", "Castrol", "Philips Auto", "Pioneer", "Turtle Wax", "3M", "Goodyear"],
        "products": ["All-Weather Tubeless Car Tyre", "Fully Synthetic Engine Oil 4L", "Super Bright LED Headlight Bulbs", "Premium Liquid Carnauba Wax", "Ultra-Soft Microfiber Towels Pack", "Touchscreen Bluetooth Car Stereo", "Ergonomic Leather Bike Riding Gloves", "Heavy Duty Portable Car Air Inflator"],
        "specs": ["High Grip Wet & Dry Roads Tread", "Advanced Wear Protection Engine Formula", "Plug & Play Direct Fit Connector", "High Gloss Mirror-Like Paint Finish", "Fast Action Inflation, Digital Auto Cut"],
        "images": [
            "https://images.unsplash.com/photo-1503376780353-7e6692767b70?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1558981806-ec527fa84c39?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1486006920555-c77dce18193b?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1511919884226-fd3cad34687c?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1494976388531-d1058494cdd8?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 299,
        "max_price": 24999,
    },
    "Baby": {
        "brands": ["Himalaya Baby", "Johnson's", "Pampers", "LuvLap", "Chicco", "Sebamed", "Mee Mee", "Fisher-Price"],
        "products": ["Ultra Comfort Tape Diapers", "Gentle Nourishing Baby Massage Oil", "Fragrance-Free Baby Wipes Tube", "Compact Folding Stroller Pram", "Anti-Colic Feeding Bottle Set", "Soft Plush Animal Teddy Toy", "Tear-Free Soft Baby Bath Wash", "Organic Baby Fruit Cereal Box"],
        "specs": ["Hypoallergenic, Pediatrician Approved", "12-Hour Dryness Core Absorption", "Pure Organic Cotton Texture", "3-Point Safety Belt Harness System", "Non-Toxic Child-Safe BPA Free Plastic"],
        "images": [
            "https://images.unsplash.com/photo-1555252333-9f8e92e65df9?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1515488042361-404e9250afef?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1544161515-4ab6ce6db874?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 199,
        "max_price": 11999,
    },
    "Pets": {
        "brands": ["Pedigree", "Whiskas", "Drools", "Royal Canin", "Trixie", "Himalaya Pets", "Kong", "Choostix"],
        "products": ["Complete Dry Dog Food Pack", "Rich Gravy Wet Cat Food Box", "Indestructible Rubber Dog Chew Toy", "Retractable Locking Pet Leash", "Odor Control Cat Litter Sand Bag", "Dual-Sided Pet Grooming Slicker Brush", "Calcium Rawhide Chewing Sticks", "Premium Aquarium Fish Food Flakes"],
        "specs": ["Balanced Nutritional Formula", "High Protein Real Meat Bites", "Promotes Healthy Teeth & Oral Hygiene", "Extends up to 5 meters", "Super Clumping Low Dust Mineral Clay"],
        "images": [
            "https://images.unsplash.com/photo-1543466835-00a7907e9de1?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1535268647977-a403b69fc756?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1583337130417-3346a1be7dee?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1583511655857-d19b40a7a54e?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 99,
        "max_price": 6999,
    },
    "Grocery": {
        "brands": ["Tata", "Fortune", "Aashirvaad", "Amul", "Nescafe", "Britannia", "Catch Spices", "Kellogg's"],
        "products": ["Premium Rozana Basmati Rice", "Chakki Fresh Wheat Atta", "Refined Mustard Cooking Oil 1L", "Pure Buffalo Ghee Premium 1L", "Classic Roasted Instant Coffee Gold", "Crisp Digestive Butter Biscuits Pack", "Whole Spices Kitchen Combo Kit", "High Fiber Crunchy Muesli Box"],
        "specs": ["Long Grain aromatic Taste", "100% Whole Wheat, No Added Maida", "Rich in Omega-3 Fats", "Freshly Sourced and Hygienically Packed", "No Added Preservatives or Artificial Colors"],
        "images": [
            "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1578916171728-46686eac8d58?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1608686207856-001b95cf60ca?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1516594798947-e65505dbb29d?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1550989460-0adf9ea622e2?auto=format&fit=crop&w=400&q=80",
        ],
        "min_price": 49,
        "max_price": 1999,
    },
}

_CATALOG_SEEDED = False


def category_to_slug(category):
    text = unquote(str(category or "")).lower().replace("&", " ")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def normalize_sku(raw_sku):
    decoded = unquote(str(raw_sku or "")).strip()
    if not decoded:
        return ""
    match = re.match(r"^(.*)-(\d+)$", decoded)
    if match:
        prefix, idx = match.groups()
        slug = category_to_slug(prefix)
        if slug == "baby-products":
            slug = "baby"
        elif slug == "pet-supplies":
            slug = "pets"
        return f"{slug}-{idx}"
    return decoded


def resolve_product_by_sku(queryset, raw_sku):
    sku = unquote(str(raw_sku or "")).strip()
    if not sku:
        return None
    product = queryset.filter(sku=sku).first()
    if product:
        return product
    normalized = normalize_sku(sku)
    if normalized and normalized != sku:
        return queryset.filter(sku=normalized).first()
    return None


def build_seed_products(per_category=50):
    products = []
    for category, cfg in CATEGORY_CATALOG_CONFIG.items():
        slug = category_to_slug(category)
        brands = cfg["brands"]
        base_names = cfg["products"]
        specs = cfg["specs"]
        images = cfg["images"]
        min_price = cfg["min_price"]
        max_price = cfg["max_price"]

        for i in range(1, per_category + 1):
            brand = brands[i % len(brands)]
            base_name = base_names[i % len(base_names)]
            spec = specs[i % len(specs)]
            name = f"{brand} {base_name} ({spec})"[:255]
            ratio = (i - 1) / max(1, per_category - 1)
            price = int(round(min_price + (max_price - min_price) * ratio))
            discount = 10 + (i * 3) % 25
            rating = Decimal(str(round(3.8 + (i * 0.17) % 1.2, 1)))
            image = images[i % len(images)]
            products.append(
                Product(
                    sku=f"{slug}-{i}",
                    category=category,
                    name=name,
                    brand=brand,
                    price=price,
                    discount=discount,
                    rating=rating,
                    image=image,
                    in_stock=(i % 10 != 0),
                )
            )
    return products


def seed_catalog_products(per_category=50):
    items = build_seed_products(per_category=per_category)
    Product.objects.bulk_create(items, ignore_conflicts=True)
    return len(items)


def ensure_catalog_seeded():
    global _CATALOG_SEEDED
    if _CATALOG_SEEDED or "test" in sys.argv:
        return
    try:
        if not Product.objects.exists():
            seed_catalog_products()
        _CATALOG_SEEDED = True
    except DatabaseError:
        pass
