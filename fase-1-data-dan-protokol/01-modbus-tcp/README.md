# 01 · Modbus TCP

[← Daftar materi](../../README.md) · Fase 1 · Data dan protokol

Sesi 1: 2 Des 2026 (dilanjutkan 3 Des). Kode ada di folder [`lab/`](lab/).

## Cara menjalankan

Butuh [uv](https://docs.astral.sh/uv/) untuk simulator dan Go sesuai versi di `go.mod` untuk client. Buka dua terminal di folder `lab/`.

```bash
# terminal 1: PLC palsu di port 5020
uv run --with pymodbus==3.16.2 python simulator.py
```

```bash
# terminal 2: client yang membaca dan menulis register
go run .
```

Jalankan client dua kali. Jumlah produk naik dari `120` ke `121`, tanda nilai yang ditulis tersimpan di simulator.

## Gambaran besar: pabrik minuman botol

![Mesin pengisi botol, konveyor di bagian bawah](../../gambar/lini-pengisian-botol.jpg)

- **Mesin**: alat fisik yang bekerja, misalnya mesin pengisi botol. Botol diangkut **konveyor** (ban berjalan).
- **Sensor**: "indra" mesin. Sensor cahaya mendeteksi botol lewat (hasilnya ON/OFF). Sensor suhu mengukur panas motor (hasilnya angka).
- **PLC** (Programmable Logic Controller): "otak" yang mengambil keputusan. Membaca sensor, menjalankan program, menyuruh konveyor jalan atau berhenti. Tetap bekerja walau backend mati.
- **Register**: kotak memori bernomor di dalam PLC. Mirip array: `register[0] = 120`.
- **Modbus**: "bahasa" untuk bertanya ke PLC lewat jaringan: "kotak nomor 0 isinya berapa?". Modbus **TCP** = versi Ethernet, port default **502**.
- **Client** = backend kita (program Go). **Server** = PLC. Server tidak pernah bicara duluan, jadi client harus bertanya berkala (**polling**).

![Sensor cahaya SICK: kaca merah memancarkan cahaya, botol lewat memotongnya](../../gambar/sensor-fotoelektrik-sick.png)

![PLC Siemens S7-1200: lampu "DI a 0–7" = input dari sensor, "DQ a" = output ke motor](../../gambar/plc-siemens-s7-1200.jpg)

Alur data:

```
botol lewat → sensor → PLC (hitungan + 1, simpan di register) → Modbus → program Go → database → dashboard
```

## Empat laci memori PLC

Memori Modbus dibagi jadi empat laci terpisah. Setiap laci punya nomor sendiri, mulai dari 0.

| Laci | Isi | Backend boleh tulis? | Contoh pabrik botol |
|---|---|---|---|
| `co` coil | ON/OFF | Ya | Perintah konveyor jalan |
| `di` discrete input | ON/OFF | Tidak (dari sensor) | Sensor botol: ada botol = ON |
| `ir` input register | Angka 0–65535 | Tidak (dari sensor) | Suhu motor `452` = 45,2 °C |
| `hr` holding register | Angka 0–65535 | Ya | Jumlah botol `120`, target per jam `500` |

- Dua pertanyaan untuk memilih laci: **ON/OFF atau angka?** dan **backend boleh mengubah atau tidak?**
- `hr` nomor 0 dan `ir` nomor 0 adalah dua kotak berbeda. Parameter jenis register yang memilih lacinya.
- Modbus tidak punya desimal. Suhu 45,2 °C disimpan sebagai `452` (dikali 10). Aturan skalanya ada di **peta register** dari pembuat mesin.
- Protokol Modbus tidak punya perintah untuk menulis `di` atau `ir`. Backend tidak bisa memalsukan data sensor.

## Kode yang jalan

### Simulator (PLC palsu) — [`lab/simulator.py`](lab/simulator.py)

```python
from pymodbus.server import StartTcpServer
from pymodbus.datastore import (
    ModbusSequentialDataBlock,   # satu laci: deretan kotak bernomor
    ModbusDeviceContext,         # satu PLC: gabungan 4 laci
    ModbusServerContext,         # "lemari" berisi PLC-PLC; single=True = satu PLC
)

device = ModbusDeviceContext(
    co=ModbusSequentialDataBlock(1, [0] * 10),
    di=ModbusSequentialDataBlock(1, [0] * 10),
    ir=ModbusSequentialDataBlock(1, [452] + [0] * 9),
    hr=ModbusSequentialDataBlock(1, [120] + [0] * 9),
)
context = ModbusServerContext(devices=device, single=True)
print("Simulator Modbus TCP jalan di port 5020")
StartTcpServer(context=context, address=("0.0.0.0", 5020))   # mirip app.listen(5020)
```

```bash
uv run --with pymodbus==3.16.2 python simulator.py
```

### Client Go — [`lab/client.go`](lab/client.go)

Library: `github.com/simonvetter/modbus` v1.6.4.

```go
client, err := modbus.NewClient(&modbus.ClientConfiguration{
	URL:     "tcp://localhost:5020",
	Timeout: 1 * time.Second, // tanpa timeout, program bisa menggantung kalau PLC mati
})
// ...client.Open(), defer client.Close()

jumlah, err := client.ReadRegister(0, modbus.HOLDING_REGISTER) // laci hr → 120
suhu, err := client.ReadRegister(0, modbus.INPUT_REGISTER)     // laci ir → 452
fmt.Printf("Suhu: %.1f C\n", float64(suhu)/10)
err = client.WriteRegister(0, jumlah+1)                         // selalu menulis ke hr
```

Hasil: run pertama `120`, run kedua `121`. Nilai yang ditulis benar-benar tersimpan di "PLC".

## Yang tadi membingungkan

- **Semua istilah baru sekaligus.** Terbantu setelah melihat foto benda aslinya dan cerita pabrik botol.
- **`undefined: modbus.clientConfiguration`**: di Go, nama berhuruf besar (`ClientConfiguration`) bisa dipakai dari luar package (*exported*), huruf kecil tidak. Mirip `export` di TypeScript.
- **Angka `1` di `ModbusSequentialDataBlock(1, ...)`**: keanehan pymodbus. Di dalamnya dikurangi 1, jadi dari client tetap dibaca sebagai alamat 0. Kalau ditulis `0`, error `0 <= address < 65535`.
- **Peringatan `deprecated`** saat simulator jalan: aman. Cara ini akan diganti di pymodbus v4, makanya versinya dikunci `3.16.2`.
- **Port 5020, bukan 502**: port di bawah 1024 butuh `sudo` di Linux.
- **Holding, bukan "handling"** register. *Hold* = menahan/menyimpan nilai yang diatur dari luar.
- **`ir` bukan khusus suhu.** `ir` untuk angka apa pun yang datang dari sensor: suhu, tekanan, berat, kecepatan.
