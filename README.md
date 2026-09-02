# Angstrom IoT Environmental Monitoring System

## Project Overview

The **Angstrom IoT Environmental Monitoring System** is an IoT-based platform developed to monitor environmental conditions and corrosion within company facilities. The system uses IoT devices equipped with multiple sensors to collect real-time environmental measurements, including **silver and copper corrosion detection** and other relevant environmental metrics.

The collected data is presented through a centralized **monitoring dashboard**, allowing authorized users to view device status, sensor conditions, environmental readings, and historical information. The system also incorporates **role-based access control (RBAC)** to ensure that users can only access functions and information appropriate to their roles.

In addition to monitoring capabilities, the system provides an **AI-powered chatbot** consisting of a **Virtual Data Scientist (VDS)** and **Virtual Business Intelligence (VBI)**. VDS focuses on analysing environmental and sensor data, while VBI provides higher-level insights to support operational and business decision-making. The chatbot also incorporates **Retrieval-Augmented Generation (RAG)** to retrieve relevant information from uploaded documents and provide more informed responses.

## Main Features

### Environmental Monitoring

- Real-time environmental monitoring
- Silver corrosion detection
- Copper corrosion detection
- Sensor data collection and historical records
- Device and sensor status monitoring

### Dashboard & Device Management

- Centralized monitoring dashboard
- IoT device management
- Device status monitoring
- Sensor status monitoring
- Location-based device organization
- Historical monitoring data

### Role-Based Access Control

- User authentication
- Role-based permissions
- Company-based user management
- Controlled access to monitoring and system features

### AI Chatbot

- **Virtual Data Scientist (VDS)** for technical and data-oriented analysis
- **Virtual Business Intelligence (VBI)** for business and operational insights
- **Retrieval-Augmented Generation (RAG)** for document-based knowledge retrieval
- Conversation and message history
- AI-assisted interpretation of environmental and corrosion data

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

- Company and user management
- Role-based access control
- Physical monitoring locations
- IoT devices and sensors
- Environmental and corrosion readings
- Dashboards
- AI chatbot conversations
- VDS and VBI
- AI models
- RAG documents

## ERD

The database ERD is provided in:

`Angstrom_IoT_Logical_ERD.drawio`

The diagram can be opened and edited using **diagrams.net (draw.io)**.

## Project Goal

The overall goal of the project is to provide a centralized IoT monitoring platform that combines **real-time environmental and corrosion monitoring with AI-assisted data analysis and business intelligence**, enabling users to better understand environmental conditions, identify potential issues, and support informed decision-making.

## Project Documentation

The project documentation is organized as follows:

```text
Project Management/
│
├── 01_Project_Overview.md
├── 02_Requirements.md
├── 03_Project_Plan.xlsx
├── 04_Task_Backlog.xlsx
├── 05_Team_Roles.md
│
├── Meetings/
│   ├── 2026-09-02.md
│   ├── 2026-09-09.md
│   └── ...
│
├── System_Design/
│   ├── ERD.drawio
│   ├── Architecture.drawio
│   ├── Use_Case.drawio
│   └── Data_Flow.drawio
│
├── Development/
│   ├── Development_Log.md
│   ├── Setup_Guide.md
│   └── Technical_Decisions.md
│
├── Testing/
│   ├── Test_Cases.xlsx
│   ├── Bug_Log.xlsx
│   └── Test_Results/
│
├── IoT/
│   ├── Device_Inventory.xlsx
│   ├── Sensor_Inventory.xlsx
│   └── Device_Testing.md
│
├── AI/
│   ├── VDS.md
│   ├── VBI.md
│   ├── RAG.md
│   └── AI_Experiments.md
│
├── Risks/
│   └── Risk_Register.xlsx
│
└── References/
    ├── Papers/
    ├── Documentation/
    └── Links.md
```

### Shared Project Folder

Project members can access and contribute to the shared project folder using the following link:

> **[Shared Project Folder](https://drive.google.com/drive/folders/17ShQYRmxdXBZvGf09qhdmQFAksahUrNZ?usp=sharing)**

