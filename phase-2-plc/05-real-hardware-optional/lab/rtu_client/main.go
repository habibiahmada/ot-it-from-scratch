// Command rtu_client reads and writes a serial (Modbus RTU) PLC.
//
// Without hardware it talks to rtu_device.py over TCP:
//
//	go run . -url rtuovertcp://localhost:5020
//
// With a real board on a USB-to-RS-485 adapter (not run in this repo):
//
//	go run . -url rtu:///dev/ttyUSB0 -speed 9600
package main

import (
	"flag"
	"fmt"
	"log"
	"time"

	"github.com/simonvetter/modbus"
)

func main() {
	url := flag.String("url", "rtuovertcp://localhost:5020", "rtu:///dev/ttyUSB0 or rtuovertcp://host:port")
	speed := flag.Uint("speed", 9600, "serial speed in baud (must match the device)")
	id := flag.Uint("id", 1, "Modbus device id (unit id) of the PLC")
	flag.Parse()

	client, err := modbus.NewClient(&modbus.ClientConfiguration{
		URL:     *url,
		Speed:   *speed,
		Timeout: 1 * time.Second,
	})
	if err != nil {
		log.Fatal(err)
	}
	if err := client.Open(); err != nil {
		log.Fatal(err)
	}
	defer client.Close()
	if err := client.SetUnitId(uint8(*id)); err != nil {
		log.Fatal(err)
	}

	count, err := client.ReadRegister(0, modbus.HOLDING_REGISTER)
	if err != nil {
		log.Fatal("read holding register 0: ", err)
	}
	fmt.Println("bottle count (holding register 0):", count)

	if err := client.WriteCoil(0, true); err != nil {
		log.Fatal("write coil 0: ", err)
	}
	run, err := client.ReadCoil(0)
	if err != nil {
		log.Fatal("read coil 0: ", err)
	}
	fmt.Println("conveyor run (coil 0) after writing ON:", run)
}
