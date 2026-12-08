import os
import app

# WARNING: this is for the hackathon demo only. It clears the local SQLite data.
if os.path.exists(app.DB_PATH):
    os.remove(app.DB_PATH)
app.init_db()
import seed_demo
print('\nDemo database reset and seeded successfully.')
