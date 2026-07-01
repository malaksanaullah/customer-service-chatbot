"""
Seeds the database with 5 sample tenants (businesses), each with branding,
an FAQ knowledge base, and mock orders. Run this once before starting the
server for the first time, or any time you want a fresh demo state.

Usage: python seed.py
"""

from database import reset_db, get_connection

TENANTS = [
    {
        "tenant_id": "techmart",
        "display_name": "TechMart Electronics",
        "brand_color": "#3182ce",
        "brand_emoji": "🔌",
        "faqs": [
            ("returns", "What is your return policy?", "You can return any item within 14 days of delivery, unused and in original packaging. Refunds process within 5-7 business days."),
            ("warranty", "Do products come with a warranty?", "All electronics come with a 1-year manufacturer warranty. File a claim through 'My Orders' > 'Warranty Claim'."),
            ("shipping", "How long does shipping take?", "Standard shipping takes 3-5 business days. Express shipping takes 1-2 business days."),
            ("payment", "What payment methods do you accept?", "Credit/debit cards, JazzCash, EasyPaisa, and Cash on Delivery for orders under Rs. 50,000."),
            ("repair", "Do you offer repair services?", "Yes, our service centers in Karachi, Lahore, and Islamabad handle repairs for items still under warranty at no cost."),
        ],
        "orders": [
            ("ORD1001", "Ayesha Khan", "Shipped", "Wireless Headphones", "2026-07-03", "TRK889321"),
            ("ORD1002", "Bilal Ahmed", "Processing", "Bluetooth Speaker", "2026-07-05", None),
        ]
    },
    {
        "tenant_id": "stylehub",
        "display_name": "StyleHub Fashion",
        "brand_color": "#d53f8c",
        "brand_emoji": "👗",
        "faqs": [
            ("returns", "Can I exchange a size?", "Yes, free size exchanges within 30 days. Original tags must still be attached."),
            ("sizing", "How do I find my size?", "Check our size guide on each product page — it includes measurements in both local and international sizing."),
            ("shipping", "How long does delivery take?", "Orders are delivered within 2-4 business days across Pakistan."),
            ("loyalty", "Do you have a rewards program?", "Yes — StyleHub Points! Earn 2 points per Rs. 100 spent, redeemable for discounts on future orders."),
            ("stock", "An item is out of stock, will it restock?", "Most items restock within 2-3 weeks. Tap 'Notify Me' on the product page and we'll email you when it's back."),
        ],
        "orders": [
            ("ORD2001", "Sara Malik", "Delivered", "Summer Dress - M", "2026-06-28", "TRK334455"),
            ("ORD2002", "Zainab Iqbal", "Processing", "Handbag", "2026-07-06", None),
        ]
    },
    {
        "tenant_id": "homeessentials",
        "display_name": "Home Essentials Co.",
        "brand_color": "#dd6b20",
        "brand_emoji": "🛋️",
        "faqs": [
            ("returns", "What is your return policy?", "Furniture and large items can be returned within 7 days; small items within 14 days. A pickup fee may apply for large items."),
            ("assembly", "Does furniture come pre-assembled?", "Most furniture requires simple self-assembly. Assembly instructions and a video guide are included with delivery."),
            ("shipping", "How long does delivery take?", "Small items: 3-5 days. Furniture: 7-10 days due to freight scheduling."),
            ("installation", "Do you offer installation services?", "Yes, professional installation is available for an extra fee — select it at checkout."),
        ],
        "orders": [
            ("ORD3001", "Usman Tariq", "Shipped", "Bookshelf", "2026-07-08", "TRK556677"),
        ]
    },
    {
        "tenant_id": "freshmart",
        "display_name": "FreshMart Grocery",
        "brand_color": "#38a169",
        "brand_emoji": "🥬",
        "faqs": [
            ("delivery", "What are your delivery time slots?", "We deliver in 2-hour slots between 8 AM and 10 PM, 7 days a week. Choose your slot at checkout."),
            ("substitution", "What happens if an item is unavailable?", "We'll substitute with a similar item of equal or greater value, or refund that item if you prefer no substitutions — set your preference in your profile."),
            ("freshness", "What if produce arrives damaged or spoiled?", "Report it within 24 hours via 'My Orders' > 'Report Issue' for an instant refund or replacement, no questions asked."),
            ("minimum", "Is there a minimum order value?", "Yes, Rs. 1,000 minimum for free delivery. Orders below that have a Rs. 100 delivery fee."),
        ],
        "orders": [
            ("ORD4001", "Hassan Raza", "Out for Delivery", "Weekly Grocery Box", "2026-07-02", "TRK998877"),
        ]
    },
    {
        "tenant_id": "booknook",
        "display_name": "BookNook",
        "brand_color": "#805ad5",
        "brand_emoji": "📚",
        "faqs": [
            ("returns", "Can I return a book?", "Books can be returned within 10 days if unread and undamaged. Signed or personalized copies are final sale."),
            ("preorder", "How do preorders work?", "You're charged when the book ships, not at order time. Estimated ship dates are shown on each preorder listing."),
            ("shipping", "How long does shipping take?", "3-6 business days depending on your city. Free shipping on orders over Rs. 2,000."),
            ("ebooks", "Do you sell ebooks?", "Not yet — currently we only sell physical books, but a digital library is planned for later this year."),
        ],
        "orders": [
            ("ORD5001", "Fatima Noor", "Delivered", "The Midnight Library", "2026-06-30", "TRK112288"),
        ]
    },
]


def seed():
    reset_db()
    with get_connection() as conn:
        c = conn.cursor()
        for tenant in TENANTS:
            c.execute(
                "INSERT INTO tenants (tenant_id, display_name, brand_color, brand_emoji) VALUES (?, ?, ?, ?)",
                (tenant["tenant_id"], tenant["display_name"], tenant["brand_color"], tenant["brand_emoji"])
            )
            for topic, question, answer in tenant["faqs"]:
                c.execute(
                    "INSERT INTO faqs (tenant_id, topic, question, answer) VALUES (?, ?, ?, ?)",
                    (tenant["tenant_id"], topic, question, answer)
                )
            for order_id, customer_name, status, items, eta, tracking_id in tenant["orders"]:
                c.execute(
                    "INSERT INTO orders (order_id, tenant_id, customer_name, status, items, eta, tracking_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (order_id, tenant["tenant_id"], customer_name, status, items, eta, tracking_id)
                )
        conn.commit()
    print(f"Seeded {len(TENANTS)} tenants successfully.")


if __name__ == "__main__":
    seed()
