# IDH-Core: Innovaas Data Hub Core

> **Version:** 2.0
> **Status:** Development
> **Last Updated:** October 2, 2025

A fully autonomous industrial data platform built with proven open-source components, designed for complete independence from vendor management consoles and cloud dependencies.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [Components](#components)
- [Data Flow](#data-flow)
- [Configuration](#configuration)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [References](#references)

---

## Overview

### What is IDH-Core?

IDH-Core is an industrial data hub that:
- **Collects** data from industrial equipment via multiple protocols (EtherNet/IP, Modbus, OPC UA, MQTT)
- **Processes** and normalizes data into a Unified Namespace structure following ISA-95 standards
- **Stores** time-series data in TimescaleDB for historical analysis
- **Routes** messages through Kafka-compatible broker for real-time streaming

### Why IDH-Core?

**Business Drivers:**
- **Independence**: Full control over industrial data without vendor lock-in
- **Cost Reduction**: Eliminate subscription fees and cloud dependencies
- **Security**: Keep sensitive manufacturing data on-premises
- **Customization**: Tailor the system to specific operational needs
- **Transparency**: Complete visibility into system behavior

### Why Not Standard UMH?

While United Manufacturing Hub (UMH) components are excellent open-source tools, their Core distribution requires:
- ❌ Mandatory authentication to management.umh.app
- ❌ Cloud-based configuration that overrides local changes
- ❌ Phone-home behavior to external servers
- ❌ Limited autonomy over system behavior

IDH-Core uses the same proven open-source components (benthos-umh, Redpanda, TimescaleDB) but configured for complete autonomy.

---

## Architecture

### System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                      Industrial Equipment                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ Coil Winding │  │  Modbus RTU  │  │   OPC UA     │          │
│  │  EtherNet/IP │  │   Devices    │  │   Servers    │          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘          │
│         │                  │                  │                   │
└─────────┼──────────────────┼──────────────────┼───────────────────┘
          │                  │                  │
          └──────────────────┼──────────────────┘
                             ↓
                   ┌─────────────────────┐
                   │     IDH-Core        │
                   │  (benthos-umh)      │
                   │  Protocol Converter │
                   └──────────┬──────────┘
                              ↓
                   ┌─────────────────────┐
                   │   Redpanda Broker   │
                   │ (Kafka Compatible)  │
                   └──────────┬──────────┘
                              ↓
          ┌───────────────────┴───────────────────┐
          │                                       │
          ↓                                       ↓
┌─────────────────────┐              ┌─────────────────────┐
│   TimescaleDB       │              │  Other Consumers    │
│  Time-Series DB     │              │  (Analytics, etc.)  │
│  (Kafka Consumer)   │              │                     │
└─────────────────────┘              └─────────────────────┘
```

### Component Stack

| Component | Technology | Purpose | Port |
|-----------|------------|---------|------|
| **Protocol Converter** | benthos-umh | Multi-protocol data ingestion | - |
| **Message Broker** | Redpanda | Kafka-compatible streaming | 9092, 29092 |
| **Time-Series DB** | TimescaleDB (PostgreSQL 16) | Historical data storage | 5434 |
| **Kafka Consumer** | benthos-umh | DB writer | - |
| **Virtual Machine** | Python/EtherNet/IP Simulator | Test data source | 44818 |

---

## Quick Start

### Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- 4GB RAM minimum
- 20GB free disk space

### Installation

1. **Clone or download the project:**
```bash
git clone <repository-url>
cd idhcore
```

2. **Start the stack:**
```bash
docker compose -f docker-compose.local.yml up -d
```

3. **Verify services are running:**
```bash
docker compose -f docker-compose.local.yml ps
```

Expected output:
```
NAME                        STATUS              PORTS
coil-winding-test           Up                  0.0.0.0:44818->44818/tcp
idh-core                    Up
idh-redpanda                Up (healthy)        0.0.0.0:9092->9092/tcp, 0.0.0.0:29092->29092/tcp
idh-timescaledb-consumer    Up
uns-timescaledb             Up (healthy)        0.0.0.0:5434->5432/tcp
```

4. **Check Kafka topics are being created:**
```bash
docker exec idh-redpanda rpk topic list
```

5. **Query data from TimescaleDB:**
```bash
docker exec -it uns-timescaledb psql -U postgres -d uns_timeseries -c "SELECT * FROM uns_data LIMIT 10;"
```

### Quick Test

Monitor data flowing through the system:
```bash
# Watch logs
docker compose -f docker-compose.local.yml logs -f idh-core

# Monitor Kafka topics
docker exec idh-redpanda rpk topic consume umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.sensors.Temperature

# Query recent data
docker exec -it uns-timescaledb psql -U postgres -d uns_timeseries -c \
  "SELECT time, tag_name, value FROM uns_data ORDER BY time DESC LIMIT 20;"
```

---

## Components

### 1. IDH-Core (Protocol Converter)

**Technology:** benthos-umh (stream processor)
**Configuration:** `benthos-config.yaml`

**Capabilities:**
- EtherNet/IP CIP tag reading
- Modbus TCP/RTU polling
- OPC UA browsing and subscription
- MQTT bridging
- Custom data transformations via Bloblang

**Current Mode:** Generating simulated data from virtual coil winding station

### 2. Redpanda (Message Broker)

**Technology:** Redpanda (Kafka-compatible)
**Purpose:** High-performance message streaming and buffering

**Features:**
- Kafka protocol compatible
- No ZooKeeper dependency
- Built-in topic management
- Consumer group coordination

**Access:**
- External: `localhost:9092`
- Internal: `redpanda:29092`

### 3. TimescaleDB (Time-Series Database)

**Technology:** TimescaleDB + PostgreSQL 16
**Configuration:** `scripts/init-timescale.sql`

**Schema:**
```sql
CREATE TABLE uns_data (
    time TIMESTAMPTZ NOT NULL,
    topic TEXT NOT NULL,
    tag_name TEXT NOT NULL,
    value DOUBLE PRECISION,
    value_bool BOOLEAN,
    location TEXT NOT NULL,
    virtual_path TEXT NOT NULL,
    source TEXT DEFAULT 'idh-core'
);

SELECT create_hypertable('uns_data', 'time');
```

**Access:**
```bash
# Connect to database
docker exec -it uns-timescaledb psql -U postgres -d uns_timeseries

# Common queries
SELECT * FROM uns_data ORDER BY time DESC LIMIT 10;
SELECT DISTINCT tag_name FROM uns_data;
SELECT COUNT(*) FROM uns_data;
```

### 4. Kafka-to-TimescaleDB Consumer

**Technology:** benthos-umh
**Configuration:** `kafka-to-timescaledb.yaml`

**Purpose:** Reads from Kafka topics and writes to TimescaleDB

**Features:**
- Batch insertion (100 records per second)
- Automatic type detection (numeric vs boolean)
- Topic metadata extraction
- Consumer group management

### 5. Coil Winding Virtual Machine

**Technology:** Python + cpppo (EtherNet/IP server)
**Source:** `machines/coil-winding/simulator.py`

**Simulated Tags (21 total):**
- **Sensors**: Temperature, SpindleRPM, WireTension, CoilResistance, CurrentDraw
- **Vibration**: VibrationX, VibrationY, VibrationZ
- **Process**: CycleActive, CycleCount, CycleTime, MachineState
- **Production**: PartsProducedToday, QualityPassRate, Efficiency
- **Status**: OverallHealth, AlarmActive, WarningCount, RuntimeHours

**Realistic Simulation:**
- Physics-based coil winding cycles (45 seconds)
- Temperature rise during operation
- Vibration correlation with spindle speed
- Quality metrics with random variation
- Fault injection capabilities

---

## Data Flow

### Unified Namespace Structure

IDH-Core implements the Unified Namespace (UNS) pattern following ISA-95 hierarchical organization:

```
umh.v1.{enterprise}.{site}.{area}.{line}.{cell}._raw.{virtual_path}.{tag_name}
│      │                                           │     │              │
│      │                                           │     │              └─ Tag Name
│      │                                           │     └─ Virtual Organization
│      │                                           └─ Data Contract
│      └─ ISA-95 Location Hierarchy
└─ Protocol Version
```

### Example Topics

```
# Sensor data
umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.sensors.Temperature
umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.sensors.SpindleRPM

# Vibration monitoring
umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.vibration.VibrationX
umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.vibration.VibrationY

# Production metrics
umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.production.Efficiency
umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.production.QualityPassRate

# Process control
umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.process.CycleActive
umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.process.CycleCount
```

### Virtual Path Organization

- **sensors/**: General sensor measurements (temperature, pressure, speed, etc.)
- **vibration/**: Vibration monitoring data (X, Y, Z axes)
- **production/**: Production metrics (efficiency, quality, throughput)
- **process/**: Process control data (cycle states, counts, timing)

### Message Format

```json
{
  "timestamp_ms": 1727654321000,
  "tag_name": "Temperature",
  "value": 32.5,
  "source": "virtual-coil-winding-172.17.0.5"
}
```

### ISA-95 Hierarchy

**Current Implementation:**
- **Enterprise**: `fcl-plant` (Fictional Component Labs)
- **Site**: `relay-line-1` (Relay Production Line 1)
- **Area**: `assembly-hall-a` (Assembly Hall A)
- **Line**: `line-1` (Production Line 1)
- **Work Cell**: `cw-l1-01` (Coil Winding Station 01)

---

## Configuration

### Docker Compose

**File:** `docker-compose.local.yml`

Key configuration options:

```yaml
# TimescaleDB
environment:
  POSTGRES_DB: uns_timeseries
  POSTGRES_USER: postgres
  POSTGRES_PASSWORD: password
ports:
  - "5434:5432"  # Change if port conflict

# Redpanda
ports:
  - "9092:9092"   # External Kafka access
  - "29092:29092" # Internal Kafka access

# Virtual Machine
environment:
  MACHINE_ID: CW-L1-01
  ETHERNET_IP_PORT: 44818
```

### Benthos Configuration

**File:** `benthos-config.yaml`

```yaml
input:
  generate:
    interval: "1s"  # Data generation frequency
    # Modify tag simulation logic here

pipeline:
  processors:
    - bloblang: |
        # Customize topic structure
        # Modify virtual path organization
        # Add data enrichment

output:
  kafka:
    addresses:
      - "redpanda:29092"
    compression: "gzip"
```

### Kafka Consumer Configuration

**File:** `kafka-to-timescaledb.yaml`

```yaml
input:
  kafka:
    topics:
      - "umh.v1.fcl-plant.relay-line-1.assembly-hall-a.line-1.cw-l1-01._raw.sensors.CoilResistance"
      # Add more topics to consume

output:
  sql_insert:
    dsn: "postgres://postgres:password@uns-timescaledb:5432/uns_timeseries?sslmode=disable"
    batching:
      count: 100    # Batch size
      period: "1s"  # Flush interval
```

### Database Initialization

**File:** `scripts/init-timescale.sql`

Executed automatically on first container startup:
- Creates TimescaleDB extension
- Creates `uns_data` table
- Converts to hypertable
- Sets up application user

---

## Development

### Project Structure

```
idhcore/
├── docker-compose.local.yml       # Main orchestration file
├── benthos-config.yaml            # Protocol converter config
├── kafka-to-timescaledb.yaml      # Database consumer config
├── scripts/
│   └── init-timescale.sql         # Database initialization
├── machines/
│   └── coil-winding/
│       ├── simulator.py           # Virtual machine
│       ├── requirements.txt       # Python dependencies
│       └── Dockerfile             # Container build
└── README.md                      # This file
```

### Adding New Data Sources

1. **Update benthos-config.yaml:**
```yaml
input:
  ethernet_ip:  # or modbus, opcua, mqtt
    endpoint: "192.168.1.100:44818"
    tags:
      - "TagName1"
      - "TagName2"
```

2. **Configure topic mapping:**
```yaml
pipeline:
  processors:
    - bloblang: |
        let location = "enterprise.site.area.line.cell"
        meta kafka_topic = "umh.v1." + $location + "._raw.sensors." + this.tag_name
```

3. **Add topics to consumer:**
```yaml
# kafka-to-timescaledb.yaml
input:
  kafka:
    topics:
      - "umh.v1.enterprise.site.area.line.cell._raw.sensors.NewTag"
```

### Customizing Virtual Paths

Edit the virtual path mapping in `benthos-config.yaml`:

```yaml
let virtual_path = match this.tag_name {
  "VibrationX" => "vibration"
  "VibrationY" => "vibration"
  "Efficiency" => "production"
  "MyCustomTag" => "custom_category"
  _ => "sensors"
}
```

### Environment Variables

Set in `docker-compose.local.yml`:

```yaml
environment:
  # TimescaleDB
  POSTGRES_DB: uns_timeseries
  POSTGRES_USER: postgres
  POSTGRES_PASSWORD: password

  # Virtual Machine
  MACHINE_ID: CW-L1-01
  ETHERNET_IP_PORT: 44818
```

---

## Troubleshooting

### Common Issues

#### Port Conflicts

**Error:** `Bind for 0.0.0.0:5434 failed: port is already allocated`

**Solution:**
```bash
# Find what's using the port
lsof -i :5434

# Stop the conflicting service or change port in docker-compose.local.yml
ports:
  - "5435:5432"  # Use different host port
```

#### Services Won't Start

**Check status:**
```bash
docker compose -f docker-compose.local.yml ps
docker compose -f docker-compose.local.yml logs [service-name]
```

**Common fixes:**
```bash
# Restart services
docker compose -f docker-compose.local.yml restart

# Full reset
docker compose -f docker-compose.local.yml down
docker compose -f docker-compose.local.yml up -d
```

#### No Data in Database

**Verify data flow:**
```bash
# Check IDH-Core is generating data
docker compose -f docker-compose.local.yml logs idh-core

# Check Kafka topics exist
docker exec idh-redpanda rpk topic list

# Check consumer is running
docker compose -f docker-compose.local.yml logs idh-timescaledb-consumer

# Verify database connection
docker exec -it uns-timescaledb psql -U postgres -d uns_timeseries -c "SELECT COUNT(*) FROM uns_data;"
```

#### Configuration Not Loading

**Verify config file is mounted:**
```bash
# Check file exists
ls -la benthos-config.yaml

# Verify mount in container
docker exec idh-core ls -la /config.yaml

# Validate YAML syntax
docker exec idh-core cat /config.yaml
```

### Diagnostic Commands

```bash
# Full system status
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# Monitor all logs
docker compose -f docker-compose.local.yml logs -f

# Resource usage
docker stats

# Network inspection
docker network inspect idhcore_network

# Kafka health check
docker exec idh-redpanda rpk cluster health

# Database health check
docker exec uns-timescaledb pg_isready -U postgres

# Test Kafka connectivity
docker exec idh-core nc -zv redpanda 29092
```

### Performance Tuning

**Increase batch size (kafka-to-timescaledb.yaml):**
```yaml
batching:
  count: 500      # Increase from 100
  period: "5s"    # Increase from 1s
```

**Adjust data generation rate (benthos-config.yaml):**
```yaml
input:
  generate:
    interval: "5s"  # Reduce from 1s
```

**Monitor database performance:**
```sql
-- Check table size
SELECT pg_size_pretty(pg_total_relation_size('uns_data'));

-- Check insert rate
SELECT COUNT(*), MAX(time), MIN(time) FROM uns_data;

-- Query performance
EXPLAIN ANALYZE SELECT * FROM uns_data WHERE time > NOW() - INTERVAL '1 hour';
```

---

## References

### Documentation

- **United Manufacturing Hub**: https://github.com/united-manufacturing-hub/united-manufacturing-hub
- **benthos-umh**: https://github.com/united-manufacturing-hub/benthos-umh
- **Benthos Documentation**: https://www.benthos.dev/docs/about
- **Redpanda**: https://docs.redpanda.com/
- **TimescaleDB**: https://docs.timescale.com/

### Industrial Standards

- **ISA-95**: Enterprise-Control System Integration
- **OPC UA**: https://opcfoundation.org/
- **EtherNet/IP**: https://www.odva.org/technology-standards/key-technologies/ethernet-ip/
- **Modbus**: https://modbus.org/

### Architecture Patterns

- **Unified Namespace**: https://learn.umh.app/lesson/chapter-2-the-rise-of-the-unified-namespace/
- **Event-Driven Architecture**: https://www.confluent.io/blog/event-driven-architecture/
- **Industrial Data Architecture**: https://learn.umh.app/blog/integrating-the-unified-namespace-into-your-enterprise-architecture-an-architects-guide/

### Additional Resources

- **Kafka Protocol**: https://kafka.apache.org/protocol.html
- **PostgreSQL**: https://www.postgresql.org/docs/
- **Docker Compose**: https://docs.docker.com/compose/

---

## License

This project uses components with the following licenses:

- **UMH Components**: Apache License 2.0
- **Redpanda**: Business Source License 1.1
- **TimescaleDB**: Timescale License (Community Edition)
- **Project Code**: MIT License

---

## Support

For issues, questions, or contributions:

1. Check the [Troubleshooting](#troubleshooting) section
2. Review Docker logs: `docker compose -f docker-compose.local.yml logs`
3. Consult component documentation linked in [References](#references)

---

**Built with ❤️ for industrial data independence**

*Last updated: October 2, 2025*
