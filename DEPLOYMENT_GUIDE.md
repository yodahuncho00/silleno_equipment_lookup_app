# Deployment Guide for Virtual Machine (VM)

This guide explains how to deploy and run the **Silleno Mechanical Equipment Lookup App** inside Docker on a Virtual Machine (Linux / Windows Server).

---

## 📁 Package Structure

The `equipment_lookup_app` directory is fully self-contained:
```
equipment_lookup_app/
├── data/
│   ├── equipment_list.csv
│   └── extracted_tags.csv
├── static/
│   ├── app.js
│   ├── style.css
│   └── logo.png
├── templates/
│   └── index.html
├── app.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .dockerignore
```

---

## 🚀 Quick Deployment Steps on the VM

### 1. Copy Files to the VM
Copy the `equipment_lookup_app` folder to the target VM (via `scp`, `rsync`, Git, or Shared Folder):
```bash
scp -r equipment_lookup_app user@your-vm-ip:/opt/equipment_lookup_app
```

### 2. Connect to the VM and Navigate to Folder
```bash
cd /opt/equipment_lookup_app
```

### 3. Build and Start Container
Run Docker Compose:
```bash
docker compose up -d --build
```
*(Or with older docker-compose: `docker-compose up -d --build`)*

---

## 🌐 Accessing the Application

Once started, the application will be accessible at:
- **`http://<VM_IP_OR_DOMAIN>:5000`**

To change the port to standard HTTP port `80`, update the port mapping in `docker-compose.yml`:
```yaml
ports:
  - "80:5000"
```
And re-run: `docker compose up -d`

---

## 🔄 Useful Docker Commands

- **Check logs:**
  ```bash
  docker compose logs -f
  ```
- **Check container status:**
  ```bash
  docker compose ps
  ```
- **Restart container:**
  ```bash
  docker compose restart
  ```
- **Stop container:**
  ```bash
  docker compose down
  ```
- **Update CSV Data:**
  You can simply replace or edit CSV files inside the `./data/` folder on the VM without rebuilding the image — changes take effect immediately on next server restart or refresh.
