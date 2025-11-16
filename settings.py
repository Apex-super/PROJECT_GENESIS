from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

# 数据库
PERSONA_DB_PATH   = Path("database/persona.db")
WEAVIATE_URL      = os.getenv("WEAVIATE_URL", "http://localhost:8080")
NEO4J_URI         = os.getenv("NEO4J_URI", "neo4j://localhost:7687")
NEO4J_USER        = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD    = os.getenv("NEO4J_PASSWORD", "password")

# 日志
TRACE_ID_HEADER = "x-trace-id"