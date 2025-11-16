# File: scripts/genesis_migration.py
from pathlib import Path
from typing import List, Dict, Any
import sqlite3
import re
import uuid
from datetime import datetime, timezone
import connectors.vector_db_connector as vector_db_connector
# (Imports for vector_db_connector and sqlite3 are assumed)

def parse_markdown_file(file_path: Path) -> List[Dict[str, str]]:
    """
    Parses a single Markdown file.
    Assumes a format (e.g., '### User (Timestamp)' followed by text).
    Returns a list of dicts:
    [{'speaker': 'user', 'text': '...', 'timestamp': 'ISO_8601_STRING'}, ...]
    """
    fragments = []
    current_speaker = None
    current_timestamp = None
    current_text = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        for line in lines:
            line = line.rstrip('\n')
            
            # 匹配 ### User (timestamp) 或 ### AI (timestamp) 格式
            header_match = re.match(r'^### (User|AI) \(([^)]+)\)$', line)
            if header_match:
                # 保存之前的片段（如果有）
                if current_speaker and current_timestamp and current_text:
                    fragments.append({
                        'speaker': current_speaker.lower(),
                        'text': '\n'.join(current_text).strip(),
                        'timestamp': current_timestamp
                    })
                
                # 开始新的片段
                current_speaker = header_match.group(1)
                current_timestamp = header_match.group(2)
                current_text = []
            
            # 如果不是标题行且当前有活跃的片段，则收集文本
            elif current_speaker and line.strip():
                current_text.append(line)
        
        # 处理最后一个片段
        if current_speaker and current_timestamp and current_text:
            fragments.append({
                'speaker': current_speaker.lower(),
                'text': '\n'.join(current_text).strip(),
                'timestamp': current_timestamp
            })
    
    except FileNotFoundError:
        print(f"Warning: File {file_path} not found")
        return []
    except Exception as e:
        print(f"Error parsing file {file_path}: {e}")
        return []
    
    return fragments

def batch_load_to_weaviate(weaviate_client: Any,
                           fragments: List[Dict],
                           source_file: str) -> List[str]:
    """
    Uses the vector_db_connector to batch-add fragments.
    Sets 'enrichment_status' to 'pending'.
    Returns the list of new Weaviate UUIDs.
    
    Logic:
    1. 转换 fragments 列表为 vector_db_connector.batch_add_fragments 所需的格式。
    2. 确保 'enrichment_status' 字段设置为 'pending'。
    3. 调用 vector_db_connector.batch_add_fragments()。
    """
    ## TODO: Integrate pre-persistence PII scrubbing via Security Proxy call here
    # Before loading fragments to Weaviate, we should call Security Proxy to scrub PII
    # This ensures that sensitive information is cleaned before persistence
    # Example: cleaned_fragments = await _call_security_proxy_for_pii_scrubbing_batch(fragments)
    
    # 转换格式以匹配 vector_db_connector.batch_add_fragments 的期望
    weaviate_fragments = []
    for fragment in fragments:
        weaviate_fragment = {
            'raw_text': fragment['text'],
            'speaker': fragment['speaker'],  # 应该是 'user' 或 'ai'
            'timestamp': fragment['timestamp'],
            'source_file': source_file,
            'enrichment_status': 'pending'
        }
        weaviate_fragments.append(weaviate_fragment)
    
    # 调用 vector_db_connector 批量添加
    try:
        weaviate_ids = vector_db_connector.batch_add_fragments(weaviate_client, weaviate_fragments)
        return weaviate_ids
    except Exception as e:
        print(f"Error loading fragments to Weaviate: {e}")
        return []

def populate_enrichment_queue(sqlite_conn: Any,
                              weaviate_ids: List[str]) -> None:
    """
    For each Weaviate ID, creates a new 'pending' job
    in the 'enrichment_queue' table in KB-1.
    
    Logic:
    1. 遍历 weaviate_ids 列表。
    2. 为每个 ID 生成一个 'job_id' (UUIDv4) 和 'created_at' (ISO 8601 UTC)。
    3. 执行 SQL INSERT 语句，将其插入 'enrichment_queue'。
    """
    cursor = sqlite_conn.cursor()
    current_time = datetime.now(timezone.utc).isoformat()
    
    for weaviate_id in weaviate_ids:
        job_id = str(uuid.uuid4())
        
        try:
            cursor.execute("""
                INSERT INTO enrichment_queue 
                (job_id, weaviate_fragment_id, status, created_at)
                VALUES (?, ?, ?, ?)
            """, (job_id, weaviate_id, 'pending', current_time))
        except Exception as e:
            print(f"Error inserting job {job_id} into enrichment_queue: {e}")
    
    sqlite_conn.commit()

def main(data_directory: Path) -> None:
    """
    Main script logic:
    1. Initializes connections to KB-1 and KB-3.
    2. Iterates through all .md files in 'data_directory'.
    3. For each file:
       a. Calls parse_markdown_file()
       b. Calls batch_load_to_weaviate()
       c. Calls populate_enrichment_queue()
    4. Logs completion.
    """
    print("Starting Genesis Migration...")
    
    # 初始化 Weaviate 连接 (KB-3)
    try:
        weaviate_client = vector_db_connector.get_weaviate_client()
        print("Connected to Weaviate (KB-3)")
        
        # 创建 schema
        vector_db_connector.create_weaviate_schema(weaviate_client)
        print("Schema created/verified")
    except Exception as e:
        print(f"Failed to connect to Weaviate or create schema: {e}")
        return
    
    # 初始化 SQLite 连接 (KB-1)
    try:
        sqlite_conn = sqlite3.connect('persona.db')
        print("Connected to SQLite (KB-1)")
    except Exception as e:
        print(f"Failed to connect to SQLite: {e}")
        return
    
    total_files_processed = 0
    total_fragments_migrated = 0
    
    try:
        # 遍历数据目录中的所有 .md 文件
        md_files = list(data_directory.glob('*.md'))
        
        if not md_files:
            print(f"No .md files found in {data_directory}")
            return
        
        print(f"Found {len(md_files)} markdown files to process")
        
        for md_file in md_files:
            print(f"\nProcessing file: {md_file.name}")
            
            # 解析 Markdown 文件
            fragments = parse_markdown_file(md_file)
            if not fragments:
                print(f"No fragments found in {md_file.name}")
                continue
            
            print(f"Parsed {len(fragments)} fragments from {md_file.name}")
            
            # 批量加载到 Weaviate
            weaviate_ids = batch_load_to_weaviate(weaviate_client, fragments, md_file.name)
            if not weaviate_ids:
                print(f"Failed to load fragments from {md_file.name} to Weaviate")
                continue
            
            print(f"Loaded {len(weaviate_ids)} fragments to Weaviate")
            
            # 填充 enrichment queue
            populate_enrichment_queue(sqlite_conn, weaviate_ids)
            print(f"Created {len(weaviate_ids)} enrichment jobs")
            
            total_files_processed += 1
            total_fragments_migrated += len(fragments)
        
        print(f"\n=== Migration Complete ===")
        print(f"Files processed: {total_files_processed}")
        print(f"Total fragments migrated: {total_fragments_migrated}")
        
    except Exception as e:
        print(f"Error during migration: {e}")
    finally:
        # 清理连接
        sqlite_conn.close()
        print("Connections closed")

def main_for_single_file(file_path: Path) -> None:
    """
    处理单个 markdown 文件的逻辑
    """
    print("Starting Genesis Migration (Single File Mode)...")
    
    # 初始化 Weaviate 连接 (KB-3)
    try:
        weaviate_client = vector_db_connector.get_weaviate_client()
        print("Connected to Weaviate (KB-3)")
        
        # 创建 schema
        vector_db_connector.create_weaviate_schema(weaviate_client)
        print("Schema created/verified")
    except Exception as e:
        print(f"Failed to connect to Weaviate or create schema: {e}")
        return
    
    # 初始化 SQLite 连接 (KB-1)
    try:
        sqlite_conn = sqlite3.connect('persona.db')
        print("Connected to SQLite (KB-1)")
    except Exception as e:
        print(f"Failed to connect to SQLite: {e}")
        return
    
    total_fragments_migrated = 0
    
    try:
        print(f"\nProcessing file: {file_path.name}")
        
        # 解析 Markdown 文件
        fragments = parse_markdown_file(file_path)
        if not fragments:
            print(f"No fragments found in {file_path.name}")
            return
        
        print(f"Parsed {len(fragments)} fragments from {file_path.name}")
        
        # 批量加载到 Weaviate
        weaviate_ids = batch_load_to_weaviate(weaviate_client, fragments, file_path.name)
        if not weaviate_ids:
            print(f"Failed to load fragments from {file_path.name} to Weaviate")
            return
        
        print(f"Loaded {len(weaviate_ids)} fragments to Weaviate")
        
        # 填充 enrichment queue
        populate_enrichment_queue(sqlite_conn, weaviate_ids)
        print(f"Created {len(weaviate_ids)} enrichment jobs")
        
        total_fragments_migrated += len(fragments)
        
        print(f"\n=== Migration Complete ===")
        print(f"Total fragments migrated: {total_fragments_migrated}")
        
    except Exception as e:
        print(f"Error during migration: {e}")
    finally:
        # 清理连接
        sqlite_conn.close()
        print("Connections closed")

# (主执行入口点)
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Genesis Migration Script')
    parser.add_argument('--input', type=str, required=True, 
                       help='Input markdown file or directory containing markdown files')
    
    args = parser.parse_args()
    
    input_path = Path(args.input)
    
    if input_path.is_file():
        # 如果是单个文件，使用特殊处理
        main_for_single_file(input_path)
    else:
        # 如果是目录，使用该目录
        main(input_path)
