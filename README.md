# Industrial Software OT/IT

Catatan belajar dan kode untuk menyambungkan PLC dan mesin pabrik ke software, mulai dari membaca register lewat Modbus sampai menyimpan datanya ke database, menampilkannya di dashboard, lalu memakainya untuk AI.

OT (operational technology) adalah dunia mesin, sensor, dan PLC di lantai pabrik. IT adalah dunia backend, database, dan dashboard di kantor. Repo ini mencatat proses belajar menjembatani keduanya dari sisi seorang developer web. Semua latihan berjalan di laptop Linux dengan simulator, tanpa perlu membeli hardware.

## Cara membaca

Setiap materi punya folder sendiri di dalam folder fasenya. Isinya `README.md` yang menjelaskan konsep, kode yang benar-benar dijalankan, dan hal yang sempat membingungkan, ditambah folder `lab/` berisi kode yang bisa langsung dicoba. Foto benda asli seperti PLC dan sensor diambil dari Wikimedia Commons, dengan sumber dan lisensinya tercatat di [`gambar/SUMBER.md`](gambar/SUMBER.md).

## Daftar materi

Tanda ✅ berarti selesai, 🟡 sedang dipelajari, dan ⬜ belum dimulai.

### Fase 1 · Data dan protokol

| Materi | Isi | Status |
|---|---|---|
| [Modbus TCP](fase-1-data-dan-protokol/01-modbus-tcp/) | Mesin, sensor, PLC, dan register. Empat jenis data Modbus, simulator pymodbus, client Go yang membaca dan menulis register, polling, alamat 0 vs 40001, nilai 32 bit. | 🟡 |

### Fase 2 · PLC

| Materi | Isi | Status |
|---|---|---|
| PLC dasar | Input dan output digital, input analog, scan cycle, ladder logic, timer, counter, OpenPLC. | ⬜ |
| PLC ke software | Peta register OpenPLC, backend membaca status mesin, menangani koneksi putus. | ⬜ |

### Fase 3 · Aliran data

| Materi | Isi | Status |
|---|---|---|
| MQTT dan Node-RED | Publish dan subscribe, topik, QoS, broker Mosquitto, flow Node-RED, Sparkplug B. | ⬜ |
| Time-series dan keandalan | Skema tabel time-series, TimescaleDB, downsampling, buffer saat koneksi putus. | ⬜ |
| OEE dan konteks produksi | Availability, performance, quality, alasan downtime, shift. | ⬜ |

### Fase 4 · SCADA dan standar

| Materi | Isi | Status |
|---|---|---|
| SCADA dan HMI | Tag, alarm, tren dan historian, desain layar operator, FUXA atau Ignition. | ⬜ |
| OPC UA | Address space, subscription, keamanan, node-opcua atau asyncua. | ⬜ |
| Keamanan OT | Pemisahan jaringan IT dan OT, read-only dulu, IEC 62443. | ⬜ |

### Proyek portofolio

| Materi | Isi | Status |
|---|---|---|
| Mini Line Monitor | OpenPLC, backend Go, PostgreSQL, dashboard Next.js, dan Docker Compose dalam satu sistem yang bisa didemokan. | ⬜ |

### Fase 5 · AI di data pabrik

| Materi | Isi | Status |
|---|---|---|
| Deteksi anomali | Statistik sederhana dan Isolation Forest. | ⬜ |
| Predictive maintenance | Tren degradasi dan perkiraan sisa umur pakai. | ⬜ |
| Computer vision untuk QC | Dataset produk OK dan NG, klasifikasi dengan YOLO. | ⬜ |
| Asisten LLM produksi | RAG dari manual mesin dan tool use ke PostgreSQL. | ⬜ |

## Alat yang dipakai

Python dengan [uv](https://docs.astral.sh/uv/) untuk simulator, Go untuk client dan backend, lalu di fase berikutnya OpenPLC, Mosquitto, Node-RED, PostgreSQL, dan Docker. Versi yang dipakai dicatat di README tiap materi.
