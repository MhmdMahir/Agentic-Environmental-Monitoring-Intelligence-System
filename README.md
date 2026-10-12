# Angstrom IoT Environmental Monitoring System

## Project Overview

The **Angstrom IoT Environmental Monitoring System** is an IoT-based platform developed to monitor environmental conditions and corrosion within company facilities. The system uses IoT devices equipped with multiple sensors to collect real-time environmental measurements, including **silver and copper corrosion detection** and other relevant environmental metrics.

The collected data is presented through a centralized **monitoring dashboard**, allowing authorized users to view device status, sensor conditions, environmental readings, and historical information. The system also incorporates **role-based access control (RBAC)** to ensure that users can only access functions and information appropriate to their roles.

In addition to monitoring capabilities, the system provides an **AI-powered chatbot** consisting of a **Virtual Data Scientist (VDS)** and **Virtual Business Intelligence (VBI)**. VDS focuses on analysing environmental and sensor data, while VBI provides higher-level insights to support operational and business decision-making. The chatbot also incorporates **Retrieval-Augmented Generation (RAG)** to retrieve relevant information from uploaded documents and provide more informed responses.

## Main Features

### Environmental Monitoring

* Real-time environmental monitoring
* Silver corrosion detection
* Copper corrosion detection
* Sensor data collection and historical records
* Device and sensor status monitoring

### Dashboard & Device Management

* Centralized monitoring dashboard
* IoT device management
* Device status monitoring
* Sensor status monitoring
* Location-based device organization
* Historical monitoring data

### Role-Based Access Control

* User authentication
* Role-based permissions
* Company-based user management
* Controlled access to monitoring and system features

### AI Chatbot

* **Virtual Data Scientist (VDS)** for technical and data-oriented analysis
* **Virtual Business Intelligence (VBI)** for business and operational insights
* **Retrieval-Augmented Generation (RAG)** for document-based knowledge retrieval
* Conversation and message history
* AI-assisted interpretation of environmental and corrosion data

## System Scope

The system is designed around the following hierarchy:

```text
Company
   │
   └── Location
          │
          └── IoT Device
                 │
                 └── Sensors
                        │
                        └── Environmental & Corrosion Readings
```

The collected data can then be accessed through the monitoring dashboard or analysed through the AI chatbot.

## Database Design

The project includes an Entity Relationship Diagram (ERD) representing the database structure required to support:

* Company and user management
* Role-based access control
* Physical monitoring locations
* IoT devices and sensors
* Environmental and corrosion readings
* Dashboards
* AI chatbot conversations
* VDS and VBI
* AI models
* RAG documents

## ERD

The database ERD is provided in:

`Angstrom_IoT_Logical_ERD.drawio`

The diagram can be opened and edited using **diagrams.net (draw.io)**.

## Project Goal

The overall goal of the project is to provide a centralized IoT monitoring platform that combines **real-time environmental and corrosion monitoring with AI-assisted data analysis and business intelligence**, enabling users to better understand environmental conditions, identify potential issues, and support informed decision-making.


> Use this link to contribute the joined folder   
> [Link](https://drive.google.com/drive/folders/17ShQYRmxdXBZvGf09qhdmQFAksahUrNZ?usp=sharing)
## Local Setup

Requires Docker, Python 3 and Node.

1. **Start Casdoor and Postgres:** `docker compose up -d`, then open http://localhost:8000 (default login `admin` / `123`, change it).
2. **Create a Casdoor application:** in Casdoor, add an organization and an application. Set its redirect URL to `http://localhost:5173/auth/callback`. Copy the client id and secret. (Or ask a teammate for the shared `.env` values.)
3. **Backend config:** `cp backend/.env.example backend/.env` and fill in the client id, secret, organization name and application name.
4. **Run the backend** (port 8080):
   ```
   cd backend
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   python -m src.main
   ```
5. **Run the frontend** (port 5173, proxies `/auth` to the backend):
   ```
   cd frontend
   npm install
   npm run dev
   ```
6. Open http://localhost:5173 and log in.

Login sessions are kept in backend memory, so restarting the backend logs everyone out.
