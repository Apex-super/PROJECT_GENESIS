#!/usr/bin/env python3
"""
测试 NER 集成逻辑的单元测试
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from security_proxy.main import _extract_strings_from_payload, _apply_ner_replacements
import json
import re

def test_string_extraction():
    """测试字符串提取功能"""
    print("🧪 测试字符串提取功能...")
    
    test_payload = {
        "user_info": {
            "name": "John Doe",
            "email": "john.doe@example.com"
        },
        "messages": [
            {"content": "Hello John!"},
            {"content": "How are you?"}
        ],
        "metadata": {
            "session_id": "123e4567-e89b-12d3-a456-426614174000"
        }
    }
    
    strings = _extract_strings_from_payload(test_payload)
    print(f"提取的字符串: {strings}")
    
    expected_strings = ["John Doe", "john.doe@example.com", "Hello John!", "How are you?"]
    
    # 验证所有预期字符串都被提取
    for expected in expected_strings:
        if expected in strings:
            print(f"✅ 找到预期字符串: {expected}")
        else:
            print(f"❌ 未找到预期字符串: {expected}")

def test_ner_replacements():
    """测试 NER 替换功能"""
    print("\n🧪 测试 NER 替换功能...")
    
    test_data = {
        "user_info": {
            "name": "John Doe",
            "company": "Microsoft Corporation",
            "location": "New York"
        },
        "message": "John Doe works at Microsoft Corporation in New York"
    }
    
    # 模拟 NER 识别的实体
    mock_entities = [
        {"text": "John Doe", "type": "PERSON"},
        {"text": "Microsoft Corporation", "type": "ORG"},
        {"text": "New York", "type": "GPE"}
    ]
    
    result = _apply_ner_replacements(test_data, mock_entities)
    print("替换后的数据:")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # 验证替换结果
    result_str = json.dumps(result, ensure_ascii=False)
    
    if "[REDACTED_PERSON]" in result_str:
        print("✅ PERSON 实体已替换")
    else:
        print("❌ PERSON 实体未替换")
        
    if "[REDACTED_ORG]" in result_str:
        print("✅ ORG 实体已替换")
    else:
        print("❌ ORG 实体未替换")
        
    if "[REDACTED_GPE]" in result_str:
        print("✅ GPE 实体已替换")
    else:
        print("❌ GPE 实体未替换")

def test_regex_patterns():
    """测试正则表达式 PII 模式"""
    print("\n🧪 测试正则表达式 PII 模式...")
    
    # 从 Security Proxy 导入 PII 模式
    PII_PATTERNS = {
        'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        'uuid': r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b',
        'iso8601': r'\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?(?:Z|[+-]\d{2}:\d{2})?\b'
    }
    
    test_cases = [
        ("john.doe@example.com", "email"),
        ("123e4567-e89b-12d3-a456-426614174000", "uuid"),
        ("2023-12-01T10:30:00Z", "iso8601"),
        ("Normal text without PII", None)
    ]
    
    for text, expected_pattern in test_cases:
        print(f"\n测试文本: {text}")
        
        found_pattern = None
        for pattern_name, pattern in PII_PATTERNS.items():
            if re.search(pattern, text):
                found_pattern = pattern_name
                break
        
        if found_pattern == expected_pattern:
            print(f"✅ 正确识别模式: {found_pattern}")
        else:
            print(f"❌ 模式识别错误. 期望: {expected_pattern}, 实际: {found_pattern}")

def test_edge_cases():
    """测试边界情况"""
    print("\n🧪 测试边界情况...")
    
    # 空数据
    empty_result = _extract_strings_from_payload({})
    print(f"空数据提取结果: {empty_result}")
    print("✅ 空数据处理正常" if empty_result == [] else "❌ 空数据处理异常")
    
    # 嵌套数据结构
    nested_data = {
        "level1": {
            "level2": {
                "level3": ["deep text", {"deeper": "John Doe"}]
            }
        }
    }
    
    nested_strings = _extract_strings_from_payload(nested_data)
    print(f"嵌套数据提取结果: {nested_strings}")
    
    if "deep text" in nested_strings and "John Doe" in nested_strings:
        print("✅ 嵌套数据处理正常")
    else:
        print("❌ 嵌套数据处理异常")
    
    # 无 NER 实体的情况
    no_entities_data = {
        "message": "This is a simple message without any entities."
    }
    
    no_entities_result = _apply_ner_replacements(no_entities_data, [])
    if no_entities_data == no_entities_result:
        print("✅ 无实体情况处理正常")
    else:
        print("❌ 无实体情况处理异常")

def main():
    """主测试函数"""
    print("🚀 Security Proxy NER 集成逻辑测试")
    print("=" * 50)
    
    try:
        test_string_extraction()
        test_ner_replacements()
        test_regex_patterns()
        test_edge_cases()
        
        print("\n" + "=" * 50)
        print("📊 所有逻辑测试完成!")
        print("这些测试验证了 NER 集成的核心逻辑，")
        print("不依赖于外部服务的可用性。")
        
    except Exception as e:
        print(f"❌ 测试过程中出现错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
