// Poller reads the bottle line once per second and keeps going when the PLC
// disappears: it reports the error, waits a little longer each time, and
// reconnects on its own.
//
// Run from the lab folder:  go run ./poller
package main

import (
	"fmt"
	"log"
	"time"

	"github.com/simonvetter/modbus"
)

type lineStatus struct {
	running      bool    // coil 0
	bottleInBeam bool    // discrete input 0
	temperature  float64 // input register 0, divided by 10
	count        uint16  // holding register 0
	total        uint32  // holding registers 1-2
	fillML       float32 // holding registers 3-4
}

func readStatus(c *modbus.ModbusClient) (s lineStatus, err error) {
	if s.running, err = c.ReadCoil(0); err != nil {
		return
	}
	if s.bottleInBeam, err = c.ReadDiscreteInput(0); err != nil {
		return
	}
	raw, err := c.ReadRegister(0, modbus.INPUT_REGISTER)
	if err != nil {
		return
	}
	s.temperature = float64(raw) / 10
	if s.count, err = c.ReadRegister(0, modbus.HOLDING_REGISTER); err != nil {
		return
	}
	if s.total, err = c.ReadUint32(1, modbus.HOLDING_REGISTER); err != nil {
		return
	}
	s.fillML, err = c.ReadFloat32(3, modbus.HOLDING_REGISTER)
	return
}

func main() {
	client, err := modbus.NewClient(&modbus.ClientConfiguration{
		URL:     "tcp://localhost:5020",
		Timeout: 1 * time.Second,
	})
	if err != nil {
		log.Fatal(err)
	}

	connected := false
	backoff := time.Second
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()

	for range ticker.C {
		if !connected {
			if err := client.Open(); err != nil {
				fmt.Printf("%s  PLC unreachable (%v), retry in %s\n", now(), err, backoff)
				time.Sleep(backoff)
				backoff = min(backoff*2, 8*time.Second)
				continue
			}
			connected, backoff = true, time.Second
			fmt.Printf("%s  connected\n", now())
		}

		s, err := readStatus(client)
		if err != nil {
			fmt.Printf("%s  read failed: %v\n", now(), err)
			client.Close()
			connected = false
			continue
		}
		fmt.Printf("%s  run=%-5t beam=%-5t temp=%.1fC count=%d total=%d fill=%.2fml\n",
			now(), s.running, s.bottleInBeam, s.temperature, s.count, s.total, s.fillML)
	}
}

func now() string { return time.Now().Format("15:04:05") }
