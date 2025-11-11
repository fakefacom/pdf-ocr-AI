import requests
import time

# 测试不同的端点
base_url = "http://127.0.0.1:1224"
endpoints_to_test = [
    "/",
    "/api/status",
    "/api/version",
    "/status",
    "/version"
]

print(f"开始测试Umi-OCR服务连接...")
print(f"基础URL: {base_url}")
print("=" * 50)

for endpoint in endpoints_to_test:
    url = base_url + endpoint
    try:
        print(f"测试端点: {endpoint}")
        response = requests.get(url, timeout=5)
        print(f"  状态码: {response.status_code}")
        print(f"  响应内容: {response.text[:100]}..." if len(response.text) > 100 else f"  响应内容: {response.text}")
        print(f"  响应头: {dict(response.headers)}")
    except Exception as e:
        print(f"  错误: {e}")
    print()
    time.sleep(1)

print("测试完成！")
