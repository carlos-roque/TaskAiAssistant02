# Neo4j Desktop Setup Instructions

## 1. Open Neo4j Desktop
Neo4j Desktop should already be installed. Open it from Applications.

## 2. Create a New Project
1. Click "New" to create a new project
2. Name it "AI Agent Project"

## 3. Create a Database
1. Click "Add" → "Local DBMS"
2. Name: "ai-agent-db"
3. Password: "password" (or update .env file with your chosen password)
4. Version: Use latest (5.x)
5. Click "Create"

## 4. Start the Database
1. Click the "Start" button on your database
2. Wait for it to show "Active"
3. The bolt URL should be: bolt://localhost:7687

## 5. Install APOC Plugin (Optional but Recommended)
1. Click on your database
2. Go to "Plugins" tab
3. Install "APOC" if available

## 6. Verify Connection
The database should now be accessible at:
- URI: bolt://localhost:7687
- Username: neo4j
- Password: password (or your chosen password)

## Next Steps
After setting up the database, run the setup script:
```bash
cd backend
source venv/bin/activate
python database/neo4j_setup.py
```