import os
import sys
import time
import docker
import time

def run_sandboxed_skill(skill_name: str, args: list = []):
    """
    Executes a skill script inside a temporary, isolated Docker container.
    """
    print(f"\\n[SECURITY] Preparing isolated sandbox execution for skill: {skill_name}")
    try:
        client = docker.from_env()
        
        # We must use the HOST machine's absolute path because we are talking to the host's Docker daemon.
        # In Docker Desktop for Windows, standard string binds often work best relying on Docker's built-in path translation.
        host_skills_path = os.environ.get("SKILLS_HOST_PATH", "d:/openclaw-agent/skills")
        host_workspace_path = os.environ.get("WORKSPACE_HOST_PATH", "d:/openclaw-agent/shared_storage")
        
        volumes = {
            host_skills_path: {'bind': '/app/skills', 'mode': 'ro'},
            host_workspace_path: {'bind': '/workspace/data', 'mode': 'rw'}
        }
        
        # Run standard python slim image as the sandbox environment
        print("[SECURITY] Spawning temporary docker container...")
        cmd = ["python", f"/app/skills/{skill_name}.py"] + args
        
        container = client.containers.run(
            "python:3.10-slim",
            command=cmd,
            volumes=volumes,
            detach=True,
            remove=True, # Auto-cleanup sandbox after execution
            network_mode="none" # Disable network access for extra security if needed
        )
        
        # Stream the output back to the main agent
        for line in container.logs(stream=True):
            print(f"[Sandbox] {line.decode('utf-8').strip()}")
            
        print("[SECURITY] Sandbox execution finished and container destroyed.\\n")
        
    except Exception as e:
        print(f"[ERROR] Sandbox execution failed: {e}")

def main():
    print("Starting OpenClaw Local Agent...")
    workspace = os.environ.get("WORKSPACE_DIR", "/workspace/data")
    print(f"Workspace configured at: {workspace}")
    
    # Check Gemini API Key
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY not found in environment!")
        sys.exit(1)
        
    print(f"Loaded LLM Model: {os.environ.get('LLM_MODEL', 'gemini-1.5-pro')}")
    print("Agent is ready and watching for tasks in the workspace...")
    
    # Simulate the agent deciding to use the sandboxed Anthropic skill
    time.sleep(3)
    print("\\n🤖 Agent decides to use an untrusted third-party Anthropic Skill...")
    run_sandboxed_skill("anthropic_sandbox_tool", ["Analyze document for PII data."])
    
    # Simple loop to keep container alive and simulate watching the workspace
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("Shutting down agent.")

if __name__ == "__main__":
    main()
