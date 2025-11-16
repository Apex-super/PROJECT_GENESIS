#!/usr/bin/env python3
"""
测试示例对话格式的解析结果
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from pathlib import Path
import scripts.genesis_migration as genesis

def test_example_file():
    """测试示例对话文件的解析"""
    example_file = Path("example_conversation_format.md")
    
    if not example_file.exists():
        print("❌ 示例文件不存在")
        return False
    
    print("🔍 解析示例对话文件...")
    fragments = genesis.parse_markdown_file(example_file)
    
    if not fragments:
        print("❌ 没有解析到任何片段")
        return False
    
    print(f"✅ 成功解析 {len(fragments)} 个片段")
    
    # 验证每个片段的结构
    for i, fragment in enumerate(fragments, 1):
        print(f"\n--- 片段 {i} ---")
        print(f"👤 发言者: {fragment['speaker']}")
        print(f"📅 时间戳: {fragment['timestamp']}")
        print(f"📝 文本长度: {len(fragment['text'])} 字符")
        print(f"📄 文本预览: {fragment['text'][:100]}...")
        
        # 验证必需字段
        if 'speaker' not in fragment or 'timestamp' not in fragment or 'text' not in fragment:
            print(f"❌ 片段 {i} 缺少必需字段")
            return False
        
        # 验证发言者标识
        if fragment['speaker'] not in ['user', 'ai']:
            print(f"❌ 片段 {i} 发言者标识无效: {fragment['speaker']}")
            return False
    
    # 统计信息
    user_fragments = [f for f in fragments if f['speaker'] == 'user']
    ai_fragments = [f for f in fragments if f['speaker'] == 'ai']
    avg_length = sum(len(f['text']) for f in fragments) / len(fragments)
    
    print(f"\n📊 统计信息:")
    print(f"   用户片段: {len(user_fragments)}")
    print(f"   AI 片段: {len(ai_fragments)}")
    print(f"   平均文本长度: {avg_length:.1f} 字符")
    
    # 质量检查
    quality_issues = []
    
    if avg_length < 50:
        quality_issues.append("平均文本长度过短，建议增加更多细节")
    
    if len(user_fragments) == 0 or len(ai_fragments) == 0:
        quality_issues.append("缺少用户或AI的发言")
    
    # 检查时间戳连续性
    timestamps = [f['timestamp'] for f in fragments]
    for i in range(1, len(timestamps)):
        try:
            prev_time = timestamps[i-1]
            curr_time = timestamps[i]
            # 简单检查时间戳格式和顺序
            if prev_time > curr_time:
                quality_issues.append(f"时间戳顺序异常: 片段 {i} 的时间早于前一个片段")
        except:
            quality_issues.append(f"时间戳格式可能有问题: 片段 {i}")
    
    if quality_issues:
        print(f"\n⚠️  质量建议:")
        for issue in quality_issues:
            print(f"   - {issue}")
    else:
        print(f"\n🎉 质量检查通过！")
    
    return True

def main():
    print("🧪 Genesis Migration 格式验证工具")
    print("=" * 50)
    
    success = test_example_file()
    
    if success:
        print("\n✅ 示例文件格式验证成功！")
        print("您可以参考这个格式准备您的 Markdown 文件。")
    else:
        print("\n❌ 示例文件格式验证失败")
        print("请检查文件格式是否符合要求。")
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
