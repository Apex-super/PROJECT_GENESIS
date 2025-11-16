#!/usr/bin/env python3
import re
import random
import datetime
import argparse
from datetime import timedelta


# V4 - 最终版，使用状态机逻辑
def process_file(input_path, output_path):
    """
    处理输入文件并生成输出文件
    
    Args:
        input_path (str): 输入文件路径
        output_path (str): 输出文件路径
    """
    try:
        with open(input_path, 'r', encoding='utf-8') as input_file, \
             open(output_path, 'w', encoding='utf-8') as output_file:
            
            last_user_timestamp = None
            current_content_block = [] # 用来收集多行文本

            def write_content_block(file_handle, content_list):
                if content_list:
                    file_handle.write('\n'.join(content_list) + '\n')
                    content_list.clear()

            for line in input_file:
                # 匹配 User 标题行
                user_match = re.match(r'^### User \((.+?)\)', line)
                if user_match:
                    # 在遇到新标题前，先把之前收集的内容块写入文件
                    write_content_block(output_file, current_content_block)
                    
                    timestamp_str = user_match.group(1)
                    try:
                        last_user_timestamp = datetime.datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                    except ValueError:
                        print(f"错误：无法解析时间戳 '{timestamp_str}'")
                        last_user_timestamp = None
                    
                    output_file.write(line.strip() + '\n')
                    continue # 处理完标题行，继续下一行

                # 匹配 AI 标记行
                if line.startswith('# A: Show thinking'):
                    # 在遇到新标题前，先把之前收集的内容块写入文件
                    write_content_block(output_file, current_content_block)
                    
                    if last_user_timestamp is None:
                        print(f"错误：AI 的发言前必须有一个用户的发言，跳过行：{line}")
                        continue
                    
                    new_timestamp = last_user_timestamp + timedelta(seconds=random.randint(180, 480))
                    formatted_timestamp = new_timestamp.isoformat().replace('+00:00', 'Z')
                    new_header = f"### AI ({formatted_timestamp})"
                    
                    output_file.write(new_header + '\n')
                    
                    # 提取并添加本行的内容
                    content = line.replace('# A: Show thinking', '').strip()
                    if content:
                        current_content_block.append(content)
                    continue # 处理完标题行，继续下一行

                # 如果不是任何标题行，就是内容行
                stripped_line = line.strip()
                if stripped_line: # 避免写入纯粹的空行
                    current_content_block.append(stripped_line)
            
            # 循环结束后，确保最后一部分内容也被写入
            write_content_block(output_file, current_content_block)
                    
    except FileNotFoundError:
        print(f"错误：找不到输入文件 '{input_path}'")
    except Exception as e:
        print(f"处理文件时发生错误：{e}")


def main():
    """主函数：设置命令行接口并调用处理函数"""
    parser = argparse.ArgumentParser(description='修复并完成对话数据')
    parser.add_argument('--input', required=True, help='输入文件路径')
    parser.add_argument('--output', required=True, help='输出文件路径')
    
    args = parser.parse_args()
    
    process_file(args.input, args.output)


if __name__ == "__main__":
    main()
