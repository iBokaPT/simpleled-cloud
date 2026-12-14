FROM fosrl/newt:1.22.2@sha256:811c1b8c383f344b60e9a264bcc4b087496de9b4a56637e7fc78e3b43c587f34 AS connector
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
COPY --from=connector /usr/local/bin/newt /usr/local/bin/newt
COPY agent.py panel.html connect.html connect.js icon.png /app/
CMD ["python", "-IBu", "/app/agent.py"]
