import os
import sys
import docker
import argparse

def test_sandbox(skill_path: str, args: list = []):
    """
    Executes an external skill script inside a temporary, isolated Docker container.
    """
    print(f"\\n[TEST] Preparing sandbox for: {skill_path}")
    
    # Ensure the skill is in the skills directory or a subdirectory
    if not skill_path.startswith("skills/"):
        print("[ERROR] Skill must be located inside the 'skills/' folder for the sandbox to mount it.")
        sys.exit(1)
        
    skill_module_path = skill_path.replace("skills/", "", 1) # ONLY remove the first prefix for the container mount

    try:
        client = docker.from_env()
        host_skills_path = os.environ.get("SKILLS_HOST_PATH", "d:/openclaw-agent/skills")
        host_workspace_path = os.environ.get("WORKSPACE_HOST_PATH", "d:/openclaw-agent/shared_storage")
        
        volumes = {
            host_skills_path: {'bind': '/app/skills', 'mode': 'ro'},
            host_workspace_path: {'bind': '/workspace/data', 'mode': 'rw'}
        }
        
        print(f"[TEST] Spawning sandbox container for {skill_path}...")
        
        # Build an auto-installation wrapper script to run inside the sandbox.
        # This allows the sandbox to pull pip dependencies like 'defusedxml' dynamically.
        package_name = skill_path.split("/")[-1].replace(".py", "") # basic heuristic
        
        # We run a bash wrapper inside the python slim container to handle pip.
        wrapper_cmd = f"""
        if [ -f "/app/skills/requirements.txt" ]; then
            pip install -r /app/skills/requirements.txt -q
        fi
        
        echo "Attempting to run script..."
        python "/app/skills/{skill_module_path}" {' '.join(args)} || (
            echo "Execution failed. Installing system build dependencies and Anthropic packages..."
            apt-get update -qq && apt-get install -y gcc python3-dev -qq > /dev/null
            pip install defusedxml pdfplumber mammoth PyPDF2 -q
            echo "Retrying script..."
            python "/app/skills/{skill_module_path}" {' '.join(args)}
        )
        """
        
        cmd = ["/bin/bash", "-c", wrapper_cmd]
        
        container = client.containers.run(
            "python:3.10-slim",
            command=cmd,
            volumes=volumes,
            detach=True,
            remove=True,
            network_mode="bridge" # Enable network access so pip can download dependencies
        )
        
        for line in container.logs(stream=True):
            print(f"[Sandbox] {line.decode('utf-8').strip()}")
            
        print("[TEST] Sandbox execution finished securely.\\n")
        
    except Exception as e:
        print(f"[ERROR] Sandbox execution failed: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test a skill inside the OpenClaw sandbox.")
    parser.add_argument("skill_path", help="Relative path to the skill.py file (must start with 'skills/')")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="Arguments to pass to the skill")
    
    args = parser.parse_args()
    test_sandbox(args.skill_path, args.args)
