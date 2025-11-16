#!/usr/bin/env python3
"""
测试 Security Proxy NER 集成功能的脚本
"""

import asyncio
import httpx
import json
from typing import Dict, Any

# 测试数据
TEST_PAYLOADS = [
    {
        "name": "Basic Person Test",
        "payload": {
            "messages": [
                {"role": "user", "content": "My name is John Doe and I live in New York"},
                {"role": "assistant", "content": "Hello John! How can I help you today?"}
            ]
        }
    },
    {
        "name": "Organization and Location Test",
        "payload": {
            "user_info": {
                "name": "Alice Smith",
                "company": "Microsoft Corporation",
                "location": "Seattle, Washington",
                "email": "alice.smith@example.com"
            },
            "conversation": "Alice works at Microsoft in Seattle. Her email is alice.smith@example.com"
        }
    },
    {
        "name": "Mixed PII Test",
        "payload": {
            "transcript": "John Doe from Google Inc. emailed me at john.doe@google.com on 2023-12-01T10:30:00Z about meeting in Mountain View.",
            "metadata": {
                "user_id": "123e4567-e89b-12d3-a456-426614174000",
                "session_id": "456e7890-e89b-12d3-a456-426614174111"
            }
        }
    }
]

async def test_security_proxy_pii_scrubbing():
    """测试 Security Proxy 的 PII 清理功能"""
    
    print("🧪 开始测试 Security Proxy NER 集成功能...")
    print("=" * 60)
    
    # Security Proxy 端点
    proxy_url = "http://localhost:8001/proxy/v1/test"
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        for i, test_case in enumerate(TEST_PAYLOADS, 1):
            print(f"\n📋 测试案例 {i}: {test_case['name']}")
            print("-" * 40)
            
            print("原始 Payload:")
            print(json.dumps(test_case["payload"], indent=2, ensure_ascii=False))
            
            try:
                # 调用 Security Proxy
                response = await client.post(
                    proxy_url,
                    json={
                        "endpoint_path": "/test",
                        "payload": test_case["payload"]
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    print("\n✅ 调用成功!")
                    
                    if "status" in result and result["status"] == "success":
                        if "data" in result:
                            cleaned_payload = result["data"]
                            print("\n清理后的 Payload:")
                            print(json.dumps(cleaned_payload, indent=2, ensure_ascii=False))
                            
                            # 检查是否有 PII 被清理
                            cleaned_str = json.dumps(cleaned_payload, ensure_ascii=False)
                            
                            # 检查预期的占位符
                            expected_placeholders = [
                                "[REDACTED_PERSON]",
                                "[REDACTED_ORG]", 
                                "[REDACTED_LOCATION]",
                                "[REDACTED]"
                            ]
                            
                            found_placeholders = []
                            for placeholder in expected_placeholders:
                                if placeholder in cleaned_str:
                                    found_placeholders.append(placeholder)
                            
                            if found_placeholders:
                                print(f"\n🔒 发现清理的占位符: {', '.join(found_placeholders)}")
                            else:
                                print("\n⚠️  未发现 PII 清理占位符")
                                
                        else:
                            print("\n⚠️  响应中未包含清理后的数据")
                    else:
                        print(f"\n❌ 响应状态异常: {result}")
                        
                else:
                    print(f"\n❌ 请求失败: {response.status_code}")
                    print(f"错误信息: {response.text}")
                    
            except httpx.RequestError as e:
                print(f"\n❌ 网络请求错误: {e}")
            except Exception as e:
                print(f"\n❌ 未知错误: {e}")
            
            print("\n" + "=" * 60)

async def test_ner_api_directly():
    """直接测试 NER API（如果可用）"""
    
    print("\n🔍 直接测试 NER API...")
    print("=" * 40)
    
    # 测试文本
    test_text = "John Doe works at Microsoft Corporation in New York. His email is john.doe@microsoft.com."
    
    # NER API 配置
    ner_url = "http://localhost:8000/ner"  # 假设的 NER 服务地址
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                ner_url,
                json={
                    "text": test_text,
                    "model": "ner-v1"
                }
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ NER API 调用成功!")
                print("识别的实体:")
                print(json.dumps(result, indent=2, ensure_ascii=False))
            else:
                print(f"❌ NER API 调用失败: {response.status_code}")
                print(f"响应: {response.text}")
                
    except httpx.RequestError as e:
        print(f"⚠️  无法连接到 NER API: {e}")
        print("这可能是因为 NER 服务未运行或配置不正确")
    except Exception as e:
        print(f"❌ 测试 NER API 时出错: {e}")

async def main():
    """主测试函数"""
    
    print("🚀 Security Proxy NER 集成测试")
    print("这个测试将验证:")
    print("1. 基本的正则表达式 PII 清理")
    print("2. NER 模型增强的实体识别")
    print("3. 类型特定的占位符替换")
    print("4. 错误处理和降级机制")
    
    # 首先测试 NER API
    await test_ner_api_directly()
    
    # 然后测试 Security Proxy 集成
    await test_security_proxy_pii_scrubbing()
    
    print("\n📊 测试完成!")
    print("如果看到清理后的占位符，说明 NER 集成工作正常")
    print("如果没有看到占位符，可能需要:")
    print("1. 检查 NER_API_URL 环境变量配置")
    print("2. 确保 NER 服务正在运行")
    print("3. 检查 Security Proxy 日志")

if __name__ == "__main__":
    asyncio.run(main())
