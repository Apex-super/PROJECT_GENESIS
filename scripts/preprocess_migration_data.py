#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
创世纪记忆预处理脚本

该脚本用于将特定格式的源聊天记录文件转换为 Project Genesis 的标准 Markdown 格式。
严格遵循 Genesis_Migration_使用指南.md 中定义的格式规范。

作者: AI Assistant
创建时间: 2025-11-15
"""

import re
import random
import datetime
import argparse
import sys
from pathlib import Path


def parse_date_line(date_str):
    """
    解析月.日格式日期，返回datetime对象
    
    Args:
        date_str (str): 月.日格式的日期字符串，如 "8.6" 或 "12.25"
        
    Returns:
        datetime.datetime: 解析后的datetime对象，年份固定为2025
    """
    try:
        # 匹配 月.日 格式
        match = re.match(r'^(\d+)\.(\d+)$', date_str.strip())
        if not match:
            raise ValueError(f"无效的日期格式: {date_str}")
        
        month = int(match.group(1))
        day = int(match.group(2))
        
        # 年份固定为2025
        return datetime.datetime(2025, month, day, 20, 0, 0, tzinfo=datetime.timezone.utc)
    
    except ValueError as e:
        raise ValueError(f"日期解析错误: {e}")


def generate_timestamp(current_date, last_timestamp):
    """
    生成新的时间戳，在last_timestamp基础上增加3-8分钟随机时间
    
    Args:
        current_date (datetime.datetime): 当前日期
        last_timestamp (datetime.datetime): 最后使用的时间戳
        
    Returns:
        datetime.datetime: 新的时间戳
    """
    if last_timestamp is None:
        # 如果没有上一个时间戳，使用当前日期的20:00:00
        return current_date.replace(hour=20, minute=0, second=0, microsecond=0)
    
    # 增加3-8分钟的随机秒数（180-480秒）
    random_seconds = random.randint(180, 480)
    new_timestamp = last_timestamp + datetime.timedelta(seconds=random_seconds)
    
    return new_timestamp


def format_timestamp(timestamp):
    """
    将datetime对象格式化为ISO 8601 UTC格式字符串
    
    Args:
        timestamp (datetime.datetime): 时间戳对象
        
    Returns:
        str: 格式化的时间戳字符串，如 "2025-01-15T14:30:00Z"
    """
    return timestamp.strftime("%Y-%m-%dT%H:%M:%SZ")


def process_source_file(input_path, output_path, verbose=False):
    """
    主处理逻辑，按行解析并转换格式
    
    Args:
        input_path (str): 输入文件路径
        output_path (str): 输出文件路径
        verbose (bool): 是否显示详细信息
    """
    # 状态变量
    current_date = None
    last_timestamp = None
    
    # 确保输出目录存在
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        with open(input_path, 'r', encoding='utf-8') as infile, \
             open(output_path, 'w', encoding='utf-8') as outfile:
            
            if verbose:
                print(f"开始处理文件: {input_path}")
                print(f"输出文件: {output_path}")
            
            lines_processed = 0
            fragments_created = 0
            
            for line_num, line in enumerate(infile, 1):
                line = line.rstrip('\n\r')
                lines_processed += 1
                
                if verbose:
                    print(f"处理第 {line_num} 行: {repr(line)}")
                
                # 检查是否为日期标记行（只包含 月.日 格式的数字）
                if re.match(r'^\d+\.\d+$', line.strip()):
                    try:
                        current_date = parse_date_line(line.strip())
                        last_timestamp = current_date  # 重置为当天20:00:00
                        if verbose:
                            print(f"  -> 日期标记: {line.strip()}, 设置当前日期为: {current_date.strftime('%Y-%m-%d')}")
                        continue
                    except ValueError as e:
                        print(f"警告: 第 {line_num} 行日期解析失败: {e}")
                        continue
                
                # 检查是否为用户发言标记行
                elif line.strip().startswith('# Q:'):
                    if current_date is None:
                        print(f"警告: 第 {line_num} 行发现用户发言但未设置日期，跳过")
                        continue
                    
                    # 生成新的时间戳
                    last_timestamp = generate_timestamp(current_date, last_timestamp)
                    timestamp_str = format_timestamp(last_timestamp)
                    
                    # 写入符合目标规范的标题行
                    outfile.write(f"### User ({timestamp_str})\n")
                    fragments_created += 1
                    
                    # 提取发言内容（去掉 "# Q:" 前缀）
                    content = line.strip()[4:].strip()
                    if content:  # 如果同一行有内容
                        outfile.write(f"{content}\n")
                    
                    if verbose:
                        print(f"  -> 用户发言: {timestamp_str}")
                
                # 检查是否为AI发言标记行
                elif line.strip().startswith('# A: Show thinking'):
                    if current_date is None:
                        print(f"警告: 第 {line_num} 行发现AI发言但未设置日期，跳过")
                        continue
                    
                    # 生成新的时间戳
                    last_timestamp = generate_timestamp(current_date, last_timestamp)
                    timestamp_str = format_timestamp(last_timestamp)
                    
                    # 写入符合目标规范的标题行
                    outfile.write(f"### AI ({timestamp_str})\n")
                    fragments_created += 1
                    
                    # 提取发言内容（去掉 "# A: Show thinking" 前缀）
                    content = line.strip()[18:].strip()
                    if content:  # 如果同一行有内容
                        outfile.write(f"{content}\n")
                    
                    if verbose:
                        print(f"  -> AI发言: {timestamp_str}")
                
                # 非标记行（对话文本），原封不动地复制
                else:
                    outfile.write(f"{line}\n")
                    if verbose and line.strip():
                        print(f"  -> 文本内容: {repr(line)}")
            
            if verbose:
                print(f"处理完成!")
                print(f"总行数: {lines_processed}")
                print(f"生成的对话片段数: {fragments_created}")
                
                if current_date:
                    print(f"最后处理的日期: {current_date.strftime('%Y-%m-%d')}")
                if last_timestamp:
                    print(f"最后的时间戳: {format_timestamp(last_timestamp)}")
    
    except FileNotFoundError:
        print(f"错误: 输入文件不存在: {input_path}")
        sys.exit(1)
    except PermissionError:
        print(f"错误: 没有文件访问权限")
        sys.exit(1)
    except Exception as e:
        print(f"错误: 处理过程中发生异常: {e}")
        sys.exit(1)


def main():
    """程序入口点，处理命令行参数"""
    parser = argparse.ArgumentParser(
        description='创世纪记忆预处理脚本 - 将聊天记录转换为Project Genesis标准格式',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python preprocess_migration_data.py
  python preprocess_migration_data.py --input my_chat.md --output processed_chat.md
  python preprocess_migration_data.py --verbose

注意: 
  - 输入文件应包含日期标记行(如: 8.6)、用户发言标记行(# Q:)和AI发言标记行(# A: Show thinking)
  - 输出文件将严格遵循Project Genesis的Markdown格式规范
        """
    )
    
    parser.add_argument(
        '--input', '-i',
        default='chat_transcript.md',
        help='输入文件路径 (默认: chat_transcript.md)'
    )
    
    parser.add_argument(
        '--output', '-o',
        default='processed_conversation.md',
        help='输出文件路径 (默认: processed_conversation.md)'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='显示详细处理信息'
    )
    
    args = parser.parse_args()
    
    # 检查输入文件是否存在
    input_file = Path(args.input)
    if not input_file.exists():
        print(f"错误: 输入文件不存在: {input_file}")
        print(f"请确认文件路径是否正确，或使用 --input 参数指定正确的文件路径")
        sys.exit(1)
    
    # 处理文件
    print("=== 创世纪记忆预处理脚本 ===")
    print(f"输入文件: {args.input}")
    print(f"输出文件: {args.output}")
    print(f"详细模式: {'开启' if args.verbose else '关闭'}")
    print()
    
    process_source_file(args.input, args.output, args.verbose)
    
    print()
    print("=== 预处理完成 ===")
    print(f"✅ 输出文件已生成: {args.output}")
    print("📝 文件格式符合Project Genesis标准规范")
    print("🚀 现在可以使用 genesis_migration.py 导入到系统中")


if __name__ == "__main__":
    main()
