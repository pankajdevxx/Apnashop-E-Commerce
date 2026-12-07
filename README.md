# ApnaShop E-Commerce

A full-stack e-commerce web application designed for online shopping workflows including product browsing, cart management, checkout, authentication, and order handling. The project was developed as a practical web application during industrial training and is structured to be easy to run locally and extend for future deployment.

## Project Overview

ApnaShop is a responsive online storefront that allows users to:
- browse products by category
- view product details and pricing
- add products to a shopping cart
- manage cart quantities and totals
- complete checkout flow
- register/login with user profiles
- interact with admin-style dashboard sections for product and order management

This repository combines a static frontend experience with a Django backend for business logic, user handling, and API-style endpoints.

## Tech Stack

- Frontend: HTML, CSS, JavaScript
- Backend: Python, Django
- Database: MySQL
- Authentication: Django auth system
- API/Integration: Django views and JSON responses
- Dev workflow: Git, GitHub, VS Code

## Features

- Multi-category shopping interface
- Product detail views with dynamic UI interactions
- Shopping cart with quantity updates
- Checkout flow with billing/shipping handling
- User registration and login
- Admin dashboard layout for ecommerce management
- Responsive design for desktop and mobile screens

## Project Structure

```bash
ApnaShop/
├── Admin/                  # Admin dashboard pages and modules
├── backend/                # Django backend app and project settings
│   ├── apnashop_project/
│   ├── migrations/
│   ├── templates/
│   ├── admin.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   ├── views.py
│   └── manage.py
├── css/                    # Shared styling files
├── html/                   # Frontend HTML pages
├── js/                     # Frontend JavaScript logic
├── README.md
├── LICENSE
└── .gitignore
```

## Local Setup

Follow these steps to run the project on your machine.

### 1. Clone the repository

```bash
git clone https://github.com/pnkj-cyber/Apnashop-E-Commerce.git
cd Apnashop-E-Commerce
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

On Windows:

```bash
venv\Scripts\activate
```

On Linux/macOS:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

If your environment requires additional packages, install them as needed before running the backend.

### 4. Configure Gmail registration emails

Copy `.env.example` to `.env` in the project root and set `EMAIL_HOST_PASSWORD` to a Google App Password for `EMAIL_HOST_USER`. Use a Google App Password, not the account's regular password. The `.env` file is ignored by Git and must never be committed.

Registration automatically sends a branded welcome email through Gmail SMTP using TLS on port 587. Restart the Django server after changing `.env`.

### 5. Configure database

This project is configured to use MySQL by default.

Update database credentials in:

```bash
backend/apnashop_project/settings.py
```

Set the following values as per your local MySQL instance:

```python
MYSQL_DATABASE
MYSQL_USER
MYSQL_PASSWORD
MYSQL_HOST
MYSQL_PORT
```

### 6. Run migrations

```bash
cd backend
python manage.py migrate
```

### 7. Start the development server

```bash
python manage.py runserver
```

Then open the browser and visit:

```text
http://127.0.0.1:8000/
```

## Nebius / Nemotron Usage

This project also demonstrates how modern AI infrastructure can be used to support development workflows. In this setup, Nebius was used as the cloud platform for AI model access, and Nemotron models were used to assist with software generation, code reasoning, and productivity-oriented tasks.

### How it was used

- For faster exploration and understanding of project requirements
- To generate structured implementation ideas for backend and frontend tasks
- To assist in debugging logic, writing cleaner code, and improving developer efficiency
- To help refine code quality and documentation with AI-supported workflows

### Practical workflow

1. Define the requirement or issue clearly.
2. Send the prompt or project context to the model through the Nebius/Nemotron environment.
3. Review the generated code suggestions, architecture ideas, and improvements.
4. Validate the output locally in the project.
5. Keep only the useful, tested changes and integrate them into the repository.

This approach helps reduce development overhead while keeping human review and testing as the final step.

## Screenshots

The project includes storefront and admin-style interfaces for browsing products and managing ecommerce workflows. Screenshot assets are present in the repository and can be referenced from the project structure or README visuals.

## Future Improvements

- Add secure payment integration (Razorpay/Stripe)
- Improve product management and order tracking
- Add cloud deployment support
- Add AI-powered product recommendations
- Expand admin analytics and reporting

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

## Author

ApnaShop E-Commerce Project

## Repository

https://github.com/pnkj-cyber/Apnashop-E-Commerce
