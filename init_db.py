"""Initialize database tables."""
import sys
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from app.core.database import engine
from app.models.database import Base
from app.core.config import settings

if __name__ == "__main__":
    print(f"Creating database tables in {settings.DATABASE_URL}...")
    try:
        Base.metadata.create_all(bind=engine)
        print("Database tables created successfully!")
        # Add is_idempotent column if missing (migration for existing DBs)
        try:
            with engine.begin() as conn:
                conn.execute(text(
                    "ALTER TABLE ingestion_jobs ADD COLUMN IF NOT EXISTS is_idempotent BOOLEAN NOT NULL DEFAULT FALSE"
                ))
            print("Database migration applied (is_idempotent column)")
        except ProgrammingError as e:
            # Column might already exist or table doesn't exist yet
            if "already exists" in str(e).lower() or "does not exist" in str(e).lower():
                print(f"Note: Migration skipped: {e}")
            else:
                print(f"Warning: Migration may have failed: {e}")
        except Exception as e:
            print(f"Warning: Could not apply migration: {e}")
    except ProgrammingError as e:
        # If tables/indexes already exist, that's okay
        if "already exists" in str(e):
            print(f"Note: Some database objects already exist: {e}")
            print("This is normal if the database was previously initialized.")
        else:
            print(f"Error creating database: {e}")
            sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)
