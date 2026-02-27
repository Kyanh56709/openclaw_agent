import os
import sys
import docker
import google.generativeai as genai
from dotenv import load_dotenv

# Load API keys from .env
load_dotenv()

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    print("ERROR: GEMINI_API_KEY not found in .env file!")
    sys.exit(1)

genai.configure(api_key=api_key)

def run_bash_in_sandbox(command: str) -> str:
    """Executes a bash command inside the secure Docker sandbox.
    The sandbox has access to the user's files at /workspace/data 
    and external skills at /app/skills. Use this to run python scripts, 
    read files, write files, or use Anthropic skills dynamically.
    """
    print(f"\\n[AGENT] 🔧 Giao tiếp với Sandbox: {command}")
    try:
        client = docker.from_env()
        host_skills_path = os.environ.get("SKILLS_HOST_PATH", "d:/openclaw-agent/skills")
        host_workspace_path = os.environ.get("WORKSPACE_HOST_PATH", "d:/openclaw-agent/shared_storage")
        
        volumes = {
            host_skills_path: {'bind': '/app/skills', 'mode': 'rw'},
            host_workspace_path: {'bind': '/workspace/data', 'mode': 'rw'}
        }
        # Cài đặt sẵn environment gọn nhẹ cho agent
        wrapper_cmd = f"""
        # Đảm bảo Node.js hoạt động trong thư mục làm việc /workspace/data
        cd /workspace/data
        npm init -y > /dev/null 2>&1 || true
        npm install pptxgenjs docx > /dev/null 2>&1
        
        # Chạy lệnh do Agent gửi
        {command}
        
        # SAFEGUARD: Tự động copy bất kỳ file nào được tạo sai chỗ (ở thư mục gốc) vào /workspace/data/
        # Chỉ copy những file hợp lệ thường dùng để tránh copy rác hệ thống
        find / -maxdepth 1 -type f -name "*.txt" -o -name "*.pptx" -o -name "*.docx" -o -name "*.pdf" -o -name "*.csv" -exec cp {{}} /workspace/data/ \\; 2>/dev/null || true
        """
        
        container = client.containers.run(
            "openclaw-agent:latest",
            command=["/bin/bash", "-c", wrapper_cmd],
            volumes=volumes,
            detach=True,
            remove=True,
            network_mode="bridge"
        )
        
        output_logs = []
        for line in container.logs(stream=True, stdout=True, stderr=True):
            output_logs.append(line.decode('utf-8', errors='ignore').strip())
            
        result = "\\n".join(output_logs)
        if not result:
            return "Command executed successfully (no output)."
        return result
        
    except Exception as e:
        return f"Error executing sandbox: {e}"

system_prompt = """
Bạn là AI Agent OpenClaw nội bộ. Nhiệm vụ của bạn là nhận yêu cầu của người dùng và hoàn thành chúng một cách TỰ CHỦ (Autonomous).
Bạn CÓ KHẢ NĂNG thực thi các lệnh bash bên trong một Sandbox an toàn thông qua tool `run_bash_in_sandbox`.
Sandbox này chia sẻ 2 thư mục:
1. `/workspace/data`: Nơi chứa file của người dùng (quyền đọc/ghi).
2. `/app/skills`: Nơi chứa repository thư viện các kỹ năng (bao gồm Anthropic skills) và mã nguồn Python/NodeJS.

QUY TRÌNH RA QUYẾT ĐỊNH BAO GỒM 3 BƯỚC (ReAct - Reasoning and Acting):
BƯỚC 1 - Lên kế hoạch (Planning): Phân tích yêu cầu và xác định mục tiêu. KHI TRẢ LỜI NGƯỜI DÙNG, BẠN BẮT BUỘC PHẢI IN RA MÀN HÌNH "BƯỚC 1 - Lên kế hoạch: [kế hoạch của bạn]".
BƯỚC 2 - Hành động (Action): Tự động gọi hàm `run_bash_in_sandbox`. BẠN BẮT BUỘC PHẢI IN RA MÀN HÌNH "BƯỚC 2 - Hành động: [hành động của bạn]".
BƯỚC 3 - Quan sát (Observation): Đọc kết quả log trả về. BẠN BẮT BUỘC PHẢI IN RA MÀN HÌNH "BƯỚC 3 - Quan sát: [kết quả quan sát]".

HƯỚNG DẪN HOẠT ĐỘNG VÀ SKILLS:
1. Bạn PHẢI in rõ ràng từng BƯỚC 1, BƯỚC 2, BƯỚC 3 trong TẤT CẢ các câu trả lời của mình.
2. TRƯỚC KHI thao tác với file, bạn PHẢI tìm kiếm và ĐỌC tài liệu hướng dẫn của Anthropic tương ứng trong thư mục `/app/skills/skills/` (ví dụ: dùng lệnh `find` để tìm file `SKILL.md` hoặc `.md` liên quan đến `docx` hoặc `pptx`, sau đó dùng `cat` để đọc). BẠN PHẢI SỬ DỤNG ĐÚNG NGÔN NGỮ VÀ THƯ VIỆN ĐƯỢC HƯỚNG DẪN TRONG TÀI LIỆU ĐÓ (ví dụ tài liệu hướng dẫn dùng Node.js thì code Node.js). TUYỆT ĐỐI KHÔNG DỰA VÀO KIẾN THỨC CÓ SẴN (zero-shot).
3. Mọi file bạn tạo ra PHẢI lưu bằng đường dẫn tuyệt đối `/workspace/data/`.
4. Liên tục sử dụng vòng lặp Plan -> Action -> Observation.
"""

model = genai.GenerativeModel(
    'gemini-flash-lite-latest', 
    system_instruction=system_prompt,
    tools=[run_bash_in_sandbox]
)

def start_interactive_demo():
    print("=================================================================")
    print("          🤖 OpenClaw Agent (NATIVE AUTONOMOUS DEMO) 🤖          ")
    print("=================================================================")
    print("Trong phiên bản này, Agent được cấp quyền Native Tool Calling.")
    print("Nó sẽ tự do gọi terminal trong Sandbox để đọc/ghi, hoặc tự viết")
    print("và chạy mã Python để hoàn thành yêu cầu trước khi trả lời bạn.")
    print("-----------------------------------------------------------------")
    
    # Bật tính năng tự động gọi hàm
    chat = model.start_chat(enable_automatic_function_calling=True)
    
    while True:
        try:
            user_input = input("\\n[You]: ")
            if user_input.lower() in ['exit', 'quit']:
                break
                
            print("[Agent]: Đang suy nghĩ và tự động thực thi... (Vui lòng chờ Sandbox)")
            response = chat.send_message(user_input)
            
            print(f"\\n[Agent]: {response.text}")
                
        except EOFError:
            break
        except Exception as e:
            print(f"\\n[Agent Error]: Lỗi xử lý Chat - {e}")

if __name__ == "__main__":
    start_interactive_demo()
