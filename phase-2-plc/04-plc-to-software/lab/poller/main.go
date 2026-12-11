// Command poller reads the bottle line's status from an OpenPLC-style Modbus
// map once per second, decodes it, and keeps running when the PLC goes away.
//
//	go run . -url tcp://localhost:5020
package main

import (
	"flag"
	"fmt"
	"log"
	"os"
	"time"

	"github.com/simonvetter/modbus"
)

// Register map of the bottle line (see the lesson README).
const (
	coilConveyor  = 0    // %QX0.0
	diBottle      = 0    // %IX0.0
	irMotorTemp   = 0    // %IW0, value x10
	hrBottleCount = 0    // %QW0
	hrBoxesFilled = 1024 // %MW0
)

// Status is one decoded snapshot of the machine.
type Status struct {
	Time         time.Time
	State        string // RUNNING, STOPPED or ALARM
	BottleSensor bool
	BottleCount  uint16
	Rejects      uint16
	BottlesInBox uint16
	BoxesFilled  uint16
	MotorTempC   float64
}

func readStatus(c *modbus.ModbusClient) (Status, error) {
	s := Status{Time: time.Now()}

	coils, err := c.ReadCoils(coilConveyor, 3) // run, box_full, alarm
	if err != nil {
		return s, fmt.Errorf("read coils: %w", err)
	}
	inputs, err := c.ReadDiscreteInputs(diBottle, 1)
	if err != nil {
		return s, fmt.Errorf("read discrete inputs: %w", err)
	}
	hr, err := c.ReadRegisters(hrBottleCount, 3, modbus.HOLDING_REGISTER)
	if err != nil {
		return s, fmt.Errorf("read holding registers: %w", err)
	}
	boxes, err := c.ReadRegister(hrBoxesFilled, modbus.HOLDING_REGISTER)
	if err != nil {
		return s, fmt.Errorf("read %%MW0: %w", err)
	}
	temp, err := c.ReadRegister(irMotorTemp, modbus.INPUT_REGISTER)
	if err != nil {
		return s, fmt.Errorf("read input register: %w", err)
	}

	switch {
	case coils[2]:
		s.State = "ALARM"
	case coils[0]:
		s.State = "RUNNING"
	default:
		s.State = "STOPPED"
	}
	s.BottleSensor = inputs[0]
	s.BottleCount, s.Rejects, s.BottlesInBox = hr[0], hr[1], hr[2]
	s.BoxesFilled = boxes
	s.MotorTempC = float64(temp) / 10
	return s, nil
}

func connect(url string) (*modbus.ModbusClient, error) {
	c, err := modbus.NewClient(&modbus.ClientConfiguration{
		URL:     url,
		Timeout: 1 * time.Second,
	})
	if err != nil {
		return nil, err
	}
	if err := c.Open(); err != nil {
		return nil, err
	}
	return c, nil
}

func main() {
	url := flag.String("url", "tcp://localhost:5020", "Modbus TCP address of the PLC")
	flag.Parse()
	log.SetFlags(log.Ltime)
	log.SetOutput(os.Stdout)

	const (
		pollEvery  = 1 * time.Second
		minBackoff = 1 * time.Second
		maxBackoff = 8 * time.Second
	)
	var (
		client    *modbus.ModbusClient
		backoff   = minBackoff
		lostAt    time.Time // zero while the link is healthy
		lastCount uint16
		haveLast  bool
	)

	for {
		// 1. make sure there is a connection
		if client == nil {
			c, err := connect(*url)
			if err != nil {
				log.Printf("connect failed: %v (retry in %s)", err, backoff)
				time.Sleep(backoff)
				backoff = min(backoff*2, maxBackoff)
				continue
			}
			client, backoff = c, minBackoff
			if !lostAt.IsZero() {
				log.Printf("RECONNECTED after %s offline", time.Since(lostAt).Round(time.Second))
				lostAt = time.Time{}
			} else {
				log.Printf("connected to %s", *url)
			}
		}

		// 2. poll
		s, err := readStatus(client)
		if err != nil {
			client.Close()
			client = nil
			if lostAt.IsZero() {
				lostAt = time.Now()
				log.Printf("CONNECTION LOST: %v", err)
				log.Printf("status = UNKNOWN (last good values are no longer shown as live)")
			}
			continue
		}

		// 3. sanity checks a dashboard cannot do on its own
		if haveLast && s.BottleCount < lastCount {
			log.Printf("WARNING: bottle count went backwards %d -> %d (PLC restarted or counter reset)",
				lastCount, s.BottleCount)
		}
		lastCount, haveLast = s.BottleCount, true

		log.Printf("%-7s count=%d rejects=%d box=%d/24 boxes=%d temp=%.1f C",
			s.State, s.BottleCount, s.Rejects, s.BottlesInBox, s.BoxesFilled, s.MotorTempC)
		time.Sleep(pollEvery)
	}
}
