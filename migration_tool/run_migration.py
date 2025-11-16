def parse_markdown_file(file_path):
    """
    解析 markdown 文件，将对话内容转换为 Python 列表
    
    Args:
        file_path (str): markdown 文件路径
        
    Returns:
        list: 包含对话字典的列表，每个字典格式为 {'user': '用户说的话', 'ai': 'AI说的话'}
    """
    conversations = []
    current_user = None
    current_ai = None
    
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            lines = file.readlines()
            
        for line in lines:
            line = line.strip()
            
            # 解析用户说的话
            if line.startswith('# Q: '):
                # 如果之前有未配对的对话，先保存
                if current_user is not None:
                    conversations.append({'user': current_user, 'ai': current_ai or ''})
                
                # 提取用户的话
                current_user = line[5:]  # 去掉 '# Q: ' 前缀
                current_ai = None
                
            # 解析AI说的话
            elif line.startswith('# A: '):
                # 提取AI的话
                current_ai = line[5:]  # 去掉 '# A: ' 前缀
        
        # 处理最后一组对话
        if current_user is not None:
            conversations.append({'user': current_user, 'ai': current_ai or ''})
            
    except FileNotFoundError:
        print(f"错误：找不到文件 {file_path}")
        return []
    except Exception as e:
        print(f"解析文件时发生错误：{e}")
        return []
    
    return conversations


if __name__ == "__main__":
    # 测试函数
    result = parse_markdown_file('sample_conversation.md')
    print("解析结果：")
    for i, conversation in enumerate(result, 1):
        print(f"\n对话 {i}:")
        print(f"用户: {conversation['user']}")
        print(f"AI: {conversation['ai']}")
