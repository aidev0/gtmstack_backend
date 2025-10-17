# GTMStack Backend

GTMStack is an AI-powered GTM (Go-To-Market) automation platform that helps sales teams manage leads, automate enrichment, qualify prospects, and assign them to SDRs intelligently.

## Features

- **Lead Management**: Import leads from CSV or Clay API
- **AI-Powered Qualification**: Automatically qualify leads using Claude AI based on customizable criteria
- **Smart Assignment**: Intelligently assign leads to SDRs based on workload and expertise
- **CRM Integration**: Seamless Salesforce integration for lead syncing
- **Campaign Management**: Organize leads into campaigns for targeted outreach
- **SDR Management**: Manage your sales development team and track performance
- **AI Chat Assistant**: Interactive AI assistant for data analysis and insights

## Tech Stack

- **Framework**: FastAPI (Python)
- **Database**: SQLite with SQLAlchemy ORM
- **AI**: Anthropic Claude API
- **Integrations**: Clay API, Salesforce API
- **Authentication**: JWT-based authentication

## Prerequisites

- Python 3.8+
- pip (Python package manager)
- Anthropic API key
- Clay API key (optional)
- Salesforce credentials (optional)

## Installation

1. Clone the repository:
```bash
git clone https://github.com/aidev0/gtmstack_backend.git
cd gtmstack_backend
```

2. Create a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create a `.env` file in the root directory:
```bash
cp .env.example .env
```

5. Configure your `.env` file with the following variables:
```env
DATABASE_URL=sqlite:///./gtmstack.db
ANTHROPIC_API_KEY=your_anthropic_api_key
SECRET_KEY=your_secret_key_for_jwt
CLAY_API_KEY=your_clay_api_key
SALESFORCE_USERNAME=your_salesforce_username
SALESFORCE_PASSWORD=your_salesforce_password
SALESFORCE_SECURITY_TOKEN=your_salesforce_security_token
```

## Running the Application

### Development Mode

```bash
./run.sh
```

Or manually:
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Quick Start

Run the quick start script to set up the database and seed initial data:
```bash
./quickstart.sh
```

## API Documentation

Once the server is running, access the interactive API documentation at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Key API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login user
- `POST /api/auth/logout` - Logout user

### Leads
- `GET /api/leads` - Get all leads
- `POST /api/leads` - Create new lead
- `GET /api/leads/{id}` - Get lead by ID
- `PUT /api/leads/{id}` - Update lead
- `DELETE /api/leads/{id}` - Delete lead

### Campaigns
- `GET /api/campaigns` - Get all campaigns
- `POST /api/campaigns` - Create campaign
- `POST /api/campaigns/{id}/leads` - Add leads to campaign

### Clay Integration
- `GET /api/clay/campaigns` - Get Clay campaigns
- `POST /api/clay/campaigns/{id}/import` - Import leads from Clay

### Qualification
- `POST /api/qualify/batch` - Batch qualify leads with AI

### Assignment
- `POST /api/assign/auto` - Auto-assign leads to SDRs

### Salesforce
- `GET /api/salesforce/leads` - Get Salesforce leads
- `POST /api/salesforce/sync` - Sync leads to Salesforce

### SDRs
- `GET /api/sdrs` - Get all SDRs
- `POST /api/sdrs` - Create SDR
- `GET /api/sdrs/{id}/stats` - Get SDR statistics

### Dashboard
- `GET /api/dashboard/stats` - Get dashboard statistics

### AI Chat
- `POST /api/chat` - Chat with AI assistant

## Database Schema

### Tables
- **users**: User accounts
- **leads**: Lead information and status
- **campaigns**: Marketing/sales campaigns
- **sdrs**: Sales Development Representatives
- **messages**: AI chat history

### Lead Status Flow
1. NEW → Initial import
2. ENRICHED → After Clay enrichment
3. QUALIFIED → After AI qualification
4. ASSIGNED → Assigned to SDR
5. CONTACTED → SDR has reached out

## Project Structure

```
backend/
├── main.py              # FastAPI application and routes
├── models.py            # SQLAlchemy database models
├── schemas.py           # Pydantic schemas for validation
├── database.py          # Database configuration
├── auth.py              # Authentication utilities
├── config.py            # Application configuration
├── requirements.txt     # Python dependencies
├── run.sh              # Start server script
├── quickstart.sh       # Quick setup script
├── services/           # External service integrations
│   ├── clay_service.py
│   └── ...
└── .env                # Environment variables (not committed)
```

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| DATABASE_URL | SQLite database URL | Yes |
| ANTHROPIC_API_KEY | Claude AI API key | Yes |
| SECRET_KEY | JWT secret key | Yes |
| CLAY_API_KEY | Clay API key | No |
| SALESFORCE_USERNAME | Salesforce username | No |
| SALESFORCE_PASSWORD | Salesforce password | No |
| SALESFORCE_SECURITY_TOKEN | Salesforce security token | No |

## Deployment

### Heroku Deployment

1. Install Heroku CLI and login:
```bash
heroku login
```

2. Create a new Heroku app:
```bash
heroku create your-app-name
```

3. Add a Procfile:
```
web: uvicorn main:app --host 0.0.0.0 --port $PORT
```

4. Set environment variables:
```bash
heroku config:set ANTHROPIC_API_KEY=your_key
heroku config:set SECRET_KEY=your_secret
# Add other env variables
```

5. Deploy:
```bash
git push heroku main
```

## Development

### Running Tests
```bash
python test_api.py
```

### Database Migrations
The application uses SQLAlchemy with automatic table creation. Tables are created on first run.

### Adding New Features
1. Define models in `models.py`
2. Create schemas in `schemas.py`
3. Add routes in `main.py`
4. Update this README

## CORS Configuration

The backend allows requests from:
- `http://localhost:3000` (local frontend)
- `http://localhost:3001`
- Your production frontend URL (configure in main.py)

## Security

- JWT-based authentication with bcrypt password hashing
- Environment variables for sensitive data
- CORS protection
- SQL injection protection via SQLAlchemy ORM

## Troubleshooting

### Database Issues
```bash
# Reset database
rm gtmstack.db
python -c "from database import Base, engine; Base.metadata.create_all(bind=engine)"
```

### Port Already in Use
```bash
# Kill process on port 8000
lsof -ti:8000 | xargs kill -9
```

## License

MIT

## Support

For issues and questions:
- Create an issue on GitHub
- Contact: support@gtmstack.com

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request
