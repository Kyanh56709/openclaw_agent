FROM python:3.10-slim

WORKDIR /app

# Install standard dependencies and Docker CLI for Sandbox Support
RUN apt-get update && \
    apt-get install -y ca-certificates curl gnupg && \
    install -m 0755 -d /etc/apt/keyrings && \
    curl -fsSL https://download.docker.com/linux/debian/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg && \
    chmod a+r /etc/apt/keyrings/docker.gpg && \
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian \
    $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null && \
    apt-get update && \
    apt-get install -y docker-ce-cli python3-dev gcc nodejs npm curl && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

RUN pip install google-generativeai python-dotenv docker defusedxml pdfplumber mammoth PyPDF2 python-pptx

# Copy the basic agent script
COPY main.py .

# Command to run the agent
CMD ["python", "main.py"]
