"""Connexions partagées du Lot 3."""
import os

from dotenv import load_dotenv
from neo4j import GraphDatabase
from pymongo import MongoClient

load_dotenv()


def mongo_db():
    uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
    return MongoClient(uri, serverSelectionTimeoutMS=5000)[os.environ.get("MONGO_DB", "scoutgraph")]


def neo4j_driver():
    driver = GraphDatabase.driver(
        os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
        auth=(os.environ.get("NEO4J_USER", "neo4j"),
              os.environ.get("NEO4J_PASSWORD", "scoutgraph123")),
    )
    driver.verify_connectivity()
    return driver
