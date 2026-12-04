"""Standalone initial MongoDB setup script: creates indexes and seeds initial data."""

from app.database import get_database, get_mongo_client
from app.seed import seed_database


def main() -> None:
    client = get_mongo_client()
    client.admin.command("ping")
    db = get_database()
    seed_database(db)
    print(f"Connected to MongoDB database '{db.name}'.")
    print("Collections initialized:", sorted(db.list_collection_names()))
    print("Users count:", db["users"].count_documents({}))
    print("Skills count:", db["skills"].count_documents({}))
    print("Jobs count:", db["jobs"].count_documents({}))


if __name__ == "__main__":
    main()
