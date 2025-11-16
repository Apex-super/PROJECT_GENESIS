import re
import random
import datetime
import argparse
from datetime import timedelta

def process_file(input_path, output_path):
    """
    Reads a potentially GBK/UTF-8 encoded file, cleans it, and formats it.
    """
    # --- START LOGIC ---
    # 尝试读取文件内容
    try:
        with open(input_path, encoding='utf-8') as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(input_path, encoding='gbk') as f:
            lines = f.readlines()
    
    # 初始化状态变量
    last_timestamp = None
    output_lines = []
    current_content_block = []
    
    # 定义内部辅助函数 write_content_block()
    def write_content_block(content_list):
        if content_list:
            output_lines.append('\n'.join(content_list))
            content_list.clear()
    
    # 主循环
    for line in lines:
        # 清洗行
        cleaned_line = line.replace('&nbsp;', ' ').strip()
        
        # 条件判断逻辑
        user_match = re.match(r'^### User \((.+?)\)', cleaned_line)
        if user_match:
            write_content_block(current_content_block)
            # 提取时间戳字符串，并将其转换为 datetime 对象，存入 last_timestamp
            timestamp_str = user_match.group(1)
            last_timestamp = datetime.datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            # 将 cleaned_line 追加到 output_lines 列表中
            output_lines.append(cleaned_line)
        
        elif cleaned_line.startswith('# Q:'):
            write_content_block(current_content_block)
            if last_timestamp is not None:
                # 计算一个新的时间戳（在 last_timestamp 上增加 180-480 秒）
                added_seconds = random.randint(180, 480)
                last_timestamp = last_timestamp + timedelta(seconds=added_seconds)
                # 格式化新时间戳为 ISO 8601 UTC 字符串
                formatted_timestamp = last_timestamp.isoformat().replace('+00:00', 'Z')
                # 构建新标题并追加到 output_lines
                output_lines.append(f"### User ({formatted_timestamp})")
            # 提取 # Q: 后面的内容，并将其存入 current_content_block
            content = cleaned_line[4:].strip()
            current_content_block.append(content)
        
        elif cleaned_line.startswith('# A:'):
            write_content_block(current_content_block)
            if last_timestamp is not None:
                # 计算一个新的时间戳（在 last_timestamp 上增加 180-480 秒）
                added_seconds = random.randint(180, 480)
                last_timestamp = last_timestamp + timedelta(seconds=added_seconds)
                # 格式化新时间戳为 ISO 8601 UTC 字符串
                formatted_timestamp = last_timestamp.isoformat().replace('+00:00', 'Z')
                # 构建新标题并追加到 output_lines
                output_lines.append(f"### AI ({formatted_timestamp})")
            # 提取 # A: 后面的内容，并将其存入 current_content_block
            content = cleaned_line[4:].strip()
            current_content_block.append(content)
        
        else:
            # 如果 cleaned_line 不为空，则将其追加到 current_content_block 列表中
            if cleaned_line:
                current_content_block.append(cleaned_line)
    
    # 收尾工作：调用 write_content_block(current_content_block) 以确保最后的内容块被写入
    write_content_block(current_content_block)
    
    # 写入输出文件
    with open(output_path, encoding='utf-8', mode='w') as f:
        f.write('\n'.join(output_lines))
    # --- END LOGIC ---

def main():
    """Sets up CLI and calls the processing function."""
    parser = argparse.ArgumentParser(
        description="Clean and format a chat transcript for Project Genesis."
    )
    parser.add_argument('--input', required=True, help='Input file path.')
    parser.add_argument('--output', required=True, help='Output file path.')
    args = parser.parse_args()
    
    try:
        process_file(args.input, args.output)
        print(f"Successfully processed '{args.input}' and created '{args.output}'.")
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()
