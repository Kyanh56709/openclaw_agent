import os
import sys
import docker
import google.generativeai as genai
from dotenv import load_dotenv

# Load API keys from .env
load_dotenv()

# Configure Gemini
api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    print("ERROR: GEMINI_API_KEY not found in .env file!")
    sys.exit(1)

genai.configure(api_key=api_key)

system_prompt = """
Bạn là AI Agent OpenClaw nội bộ. Nhiệm vụ của bạn là nhận yêu cầu của người dùng và sử dụng công cụ sandbox khi cần thiết.
Bạn có quyền truy cập vào storage.

Nếu người dùng yêu cầu phân tích hay đọc file, hãy gọi công cụ đọc file bằng CÚ PHÁP:
[TOOL_CALL: skills/workspace_reader.py]

Nếu người dùng yêu cầu GHI, LƯU, HOẶC tóm tắt RỒI LƯU vào file mới (hoặc ghi đè), hãy gọi công cụ viết file. Cú pháp bắt buộc CÓ KHOẢNG TRẮNG giữa tên file và nội dung:
[TOOL_CALL: skills/workspace_writer.py <tên_file.txt> <Nội dung chi tiết bạn muốn lưu vào đây...>]

LƯU Ý: Mỗi lần gửi tin nhắn, bạn CHỈ ĐƯỢC GỌI 1 TOOL. Đợi tôi trả kết quả tool rồi mới tiếp tục gọi tool khác nếu cần.
Sau khi công cụ trả về kết quả thành công, hãy thực hiện yêu cầu tiếp theo hoặc báo cáo hoàn thành bằng tiếng Việt.
"""

model = genai.GenerativeModel('gemini-flash-lite-latest', system_instruction=system_prompt)

def run_sandboxed_skill(skill_path: str, args: list = []) -> str:
    """Executes a skill inside the sandbox and returns its string output."""
    print(f"\n[AGENT] 🔧 Invoking OpenClaw Sandbox to run: {skill_path}...")
    try:
        client = docker.from_env()
        host_skills_path = os.environ.get("SKILLS_HOST_PATH", "d:/openclaw-agent/skills")
        host_workspace_path = os.environ.get("WORKSPACE_HOST_PATH", "d:/openclaw-agent/shared_storage")
        
        volumes = {
            host_skills_path: {'bind': '/app/skills', 'mode': 'ro'},
            host_workspace_path: {'bind': '/workspace/data', 'mode': 'rw'}
        }
        
        # Format path for container mount
        skill_module_path = skill_path.replace("skills/", "", 1)
        
        wrapper_cmd = f"""
        python "/app/skills/{skill_module_path}" {' '.join(args)} || (
            echo "Execution failed. Installing Anthropic dependencies..."
            apt-get update -qq && apt-get install -y gcc python3-dev -qq > /dev/null
            pip install defusedxml pdfplumber mammoth PyPDF2 -q
            python "/app/skills/{skill_module_path}" {' '.join(args)}
        )
        """
        
        container = client.containers.run(
            "python:3.10-slim",
            command=["/bin/bash", "-c", wrapper_cmd],
            volumes=volumes,
            detach=True,
            remove=True,
            network_mode="bridge"
        )
        
        # Wait for container to finish and capture output
        output_logs = []
        for line in container.logs(stream=True):
            output_logs.append(line.decode('utf-8').strip())
            
        print("[AGENT] ✅ Sandbox skill executed successfully.")
        return "\\n".join(output_logs)
        
    except Exception as e:
        return f"Error executing sandbox: {e}"

def start_interactive_demo():
    print("=================================================================")
    print("                🤖 OpenClaw Agent Chat Demo 🤖                   ")
    print("=================================================================")
    print("Type your message below. (Type 'exit' to quit)")
    print("Example: 'Summarize the meeting_transcript.txt file in storage with anthropic unpack tool'")
    print("-----------------------------------------------------------------")
    
    chat = model.start_chat(history=[])
    
    while True:
        try:
            user_input = input("\\n[You]: ")
            if user_input.lower() in ['exit', 'quit']:
                break
                
            print("[Agent]: Đang suy nghĩ...")
            response = chat.send_message(user_input)
            reply = response.text
            
            # Super simple tool-calling interceptor
            if "[TOOL_CALL:" in reply:
                # Extract the command: [TOOL_CALL: path/to/skill.py arg1 arg2]
                call_str = reply.split("[TOOL_CALL:")[1].split("]")[0].strip()
                parts = call_str.split(" ")
                skill = parts[0]
                args = parts[1:] if len(parts) > 1 else []
                
                # Print the reasoning leading up to the tool call
                print(f"[Agent]: {reply.split('[TOOL_CALL')[0].strip()}")
                
                # Execute Sandbox
                sandbox_result = run_sandboxed_skill(skill, list(args))
                
                # Send the result BACK to Gemini to get the final summary
                print("[Agent]: Đã nhận dữ liệu. Đang tổng hợp...")
                final_response = chat.send_message(f"Kết quả trả về từ công cụ Sandbox:\\n{sandbox_result}\\n\\nHãy thực hiện yêu cầu ban đầu dựa trên nội dung được đọc từ storage này.")
                print(f"\\n[Agent]: {final_response.text}")
            else:
                print(f"\\n[Agent]: {reply}")
                
        except EOFError:
            break
        except Exception as e:
            print(f"\\n[Agent Error]: Lỗi xử lý Chat - {e}")

if __name__ == "__main__":
    start_interactive_demo()
