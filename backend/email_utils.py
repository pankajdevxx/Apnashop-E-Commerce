import logging
import os
import threading
from django.conf import settings
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)

WELCOME_EMAIL_SUBJECT = "Welcome to ApnaShop - Registration Successful! 🎉"


def _build_welcome_email_html(name, email, user_type='buyer', username=''):
    role_display = "Supplier / Seller" if user_type == "supplier" else "Customer / Buyer"
    display_name = name or username or "Valued Member"
    account_username = username or (email.split('@')[0] if email else 'user')
    app_base_url = os.environ.get('APP_BASE_URL', '').strip().rstrip('/')
    if not app_base_url:
        prod_host = os.environ.get('VERCEL_PROJECT_PRODUCTION_URL', '').strip()
        app_base_url = f"https://{prod_host}" if prod_host else "http://127.0.0.1:8000"

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{WELCOME_EMAIL_SUBJECT}</title>
    <style>
        body {{
            margin: 0;
            padding: 0;
            background-color: #f4f7fc;
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Helvetica, Arial, sans-serif;
            color: #2d3748;
            -webkit-font-smoothing: antialiased;
        }}
        .container {{
            max-width: 600px;
            margin: 30px auto;
            background: #ffffff;
            border-radius: 12px;
            overflow: hidden;
            box-shadow: 0 10px 25px rgba(0, 0, 0, 0.06);
            border: 1px solid #e2e8f0;
        }}
        .header {{
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 50%, #4338ca 100%);
            padding: 36px 30px;
            text-align: center;
            color: #ffffff;
        }}
        .header h1 {{
            margin: 0 0 8px;
            font-size: 28px;
            font-weight: 800;
            letter-spacing: -0.5px;
        }}
        .header .badge {{
            display: inline-block;
            background: rgba(255, 255, 255, 0.2);
            backdrop-filter: blur(4px);
            padding: 4px 14px;
            border-radius: 20px;
            font-size: 13px;
            font-weight: 600;
            letter-spacing: 0.5px;
            text-transform: uppercase;
        }}
        .body-content {{
            padding: 32px 30px;
        }}
        .greeting {{
            font-size: 20px;
            font-weight: 700;
            color: #1e293b;
            margin-bottom: 12px;
        }}
        .lead-text {{
            font-size: 15px;
            line-height: 1.6;
            color: #475569;
            margin-bottom: 24px;
        }}
        .info-card {{
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-left: 4px solid #2563eb;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 24px;
        }}
        .info-card h3 {{
            margin: 0 0 14px 0;
            font-size: 15px;
            font-weight: 700;
            color: #1e293b;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .info-row {{
            display: flex;
            justify-content: space-between;
            padding: 6px 0;
            font-size: 14px;
            border-bottom: 1px dashed #e2e8f0;
        }}
        .info-row:last-child {{
            border-bottom: none;
        }}
        .info-label {{
            color: #64748b;
            font-weight: 500;
        }}
        .info-value {{
            color: #0f172a;
            font-weight: 600;
            text-align: right;
        }}
        .features-grid {{
            margin-bottom: 24px;
        }}
        .feature-item {{
            margin-bottom: 12px;
            font-size: 14px;
            color: #475569;
            line-height: 1.5;
        }}
        .feature-icon {{
            color: #2563eb;
            font-weight: bold;
            margin-right: 6px;
        }}
        .cta-container {{
            text-align: center;
            margin: 30px 0 10px;
        }}
        .cta-button {{
            display: inline-block;
            background: #2563eb;
            color: #ffffff !important;
            text-decoration: none;
            padding: 13px 32px;
            border-radius: 8px;
            font-weight: 700;
            font-size: 15px;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.3);
        }}
        .footer {{
            background: #f1f5f9;
            padding: 20px 30px;
            text-align: center;
            font-size: 12px;
            color: #64748b;
            border-top: 1px solid #e2e8f0;
        }}
        .footer p {{
            margin: 4px 0;
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- Header -->
        <div class="header">
            <div class="badge">Welcome to the Family</div>
            <h1>ApnaShop</h1>
            <p style="margin: 0; opacity: 0.9; font-size: 14px;">Your One-Stop E-Commerce Destination</p>
        </div>

        <!-- Body -->
        <div class="body-content">
            <div class="greeting">Hello {display_name}, 👋</div>
            <p class="lead-text">
                Thank you for joining <strong>ApnaShop</strong>! Your account has been successfully created and is now active. We are thrilled to have you onboard.
            </p>

            <!-- Account Summary Card -->
            <div class="info-card">
                <h3>Account Details</h3>
                <div class="info-row">
                    <span class="info-label">Full Name:</span>
                    <span class="info-value">{display_name}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Username:</span>
                    <span class="info-value">{account_username}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Registered Email:</span>
                    <span class="info-value">{email}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Account Role:</span>
                    <span class="info-value">{role_display}</span>
                </div>
            </div>

            <!-- What You Can Do Next -->
            <div class="features-grid">
                <div class="feature-item">
                    <span class="feature-icon">✓</span> <strong>Explore Trending Products:</strong> Discover premium deals and discounts across multiple categories.
                </div>
                <div class="feature-item">
                    <span class="feature-icon">✓</span> <strong>Fast & Secure Checkout:</strong> Experience seamless ordering with real-time tracking.
                </div>
                <div class="feature-item">
                    <span class="feature-icon">✓</span> <strong>24/7 Dedicated Support:</strong> We are always here to ensure your shopping journey is delightful.
                </div>
            </div>

            <!-- CTA -->
            <div class="cta-container">
                <a href="{app_base_url}/" class="cta-button" target="_blank">Start Shopping Now</a>
            </div>
        </div>

        <!-- Footer -->
        <div class="footer">
            <p><strong>ApnaShop E-Commerce Platform</strong></p>
            <p>Sent from <em>developerdailybuildup@gmail.com</em></p>
            <p>If you did not register for an ApnaShop account, please ignore this email or contact support.</p>
            <p style="margin-top: 10px; font-size: 11px; color: #94a3b8;">© 2026 ApnaShop. All rights reserved.</p>
        </div>
    </div>
</body>
</html>
"""
    return html_content


def _build_welcome_email_plaintext(name, email, user_type='buyer', username=''):
    role_display = "Supplier / Seller" if user_type == "supplier" else "Customer / Buyer"
    display_name = name or username or "Valued Member"
    account_username = username or (email.split('@')[0] if email else 'user')
    app_base_url = os.environ.get('APP_BASE_URL', '').strip().rstrip('/')
    if not app_base_url:
        prod_host = os.environ.get('VERCEL_PROJECT_PRODUCTION_URL', '').strip()
        app_base_url = f"https://{prod_host}" if prod_host else "http://127.0.0.1:8000"

    return f"""Hello {display_name},

Welcome to ApnaShop! Your registration was successful.

Account Details:
- Name: {display_name}
- Username: {account_username}
- Email: {email}
- Account Type: {role_display}

Start exploring great deals and enjoy seamless shopping with ApnaShop.

Thank you,
The ApnaShop Team
(developerdailybuildup@gmail.com)
"""


def _send_email_worker(subject, text_content, html_content, recipient_email, from_email):
    """Worker function to perform the SMTP dispatch safely."""
    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=from_email,
            to=[recipient_email]
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send(fail_silently=False)
        logger.info(f"Successfully sent welcome email to {recipient_email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send welcome email to {recipient_email}: {e}")
        return False


def send_registration_welcome_email(user_email, user_name='', user_type='buyer', username='', async_send=True):
    """
    Sends a welcome email with a clear subject heading to the newly registered user.
    
    Args:
        user_email (str): Recipient's email address.
        user_name (str): Full name of the user.
        user_type (str): 'buyer', 'supplier', or 'admin'.
        username (str): Registered username.
        async_send (bool): If True, sends in a daemon background thread so registration API is not blocked.
    
    Returns:
        bool: True if synchronous send succeeded or if async dispatch thread was started.
    """
    if not user_email or '@' not in str(user_email):
        logger.warning(f"Skipping welcome email: invalid email address '{user_email}'")
        return False

    user_email = str(user_email).strip().lower()
    subject = WELCOME_EMAIL_SUBJECT
    html_content = _build_welcome_email_html(
        name=user_name,
        email=user_email,
        user_type=user_type,
        username=username
    )
    text_content = _build_welcome_email_plaintext(
        name=user_name,
        email=user_email,
        user_type=user_type,
        username=username
    )
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'ApnaShop <developerdailybuildup@gmail.com>')

    if async_send:
        thread = threading.Thread(
            target=_send_email_worker,
            args=(subject, text_content, html_content, user_email, from_email),
            daemon=True
        )
        thread.start()
        return True
    else:
        return _send_email_worker(subject, text_content, html_content, user_email, from_email)
