package main

import (
	"fmt"
	"time"

	"github.com/simonvetter/modbus"
)

// Register map of the bottle line, kept in one place so the same collector
// can be pointed at another machine by changing only this block.
const (
	coilConveyorRun = 0 // coil 0: conveyor run command
	diLightSensor   = 0 // discrete input 0: bottle in the light beam
	hrBottleCount   = 0 // holding register 0: bottle counter
	irMotorTemp     = 0 // input register 0: motor temperature x10
	tempScale       = 10.0
)

// Reading is one poll of the machine.
type Reading struct {
	TS          time.Time `json:"ts"`
	Running     bool      `json:"running"`
	Sensor      bool      `json:"sensor"`
	BottleCount uint16    `json:"bottle_count"`
	MotorTempC  float64   `json:"motor_temp_c"`
}

// PLC wraps the Modbus client and reconnects after a failure.
type PLC struct {
	url    string
	client *modbus.ModbusClient
	open   bool
}

func NewPLC(url string) (*PLC, error) {
	c, err := modbus.NewClient(&modbus.ClientConfiguration{URL: url, Timeout: 1 * time.Second})
	if err != nil {
		return nil, err
	}
	return &PLC{url: url, client: c}, nil
}

// Read only reads. The collector never writes to the PLC (read-only first).
func (p *PLC) Read() (Reading, error) {
	if !p.open {
		if err := p.client.Open(); err != nil {
			return Reading{}, fmt.Errorf("connect %s: %w", p.url, err)
		}
		p.open = true
	}
	r := Reading{TS: time.Now().UTC()}
	fail := func(err error) (Reading, error) {
		p.client.Close() // drop the broken socket; the next poll reconnects
		p.open = false
		return Reading{}, err
	}
	run, err := p.client.ReadCoil(coilConveyorRun)
	if err != nil {
		return fail(err)
	}
	sensor, err := p.client.ReadDiscreteInput(diLightSensor)
	if err != nil {
		return fail(err)
	}
	count, err := p.client.ReadRegister(hrBottleCount, modbus.HOLDING_REGISTER)
	if err != nil {
		return fail(err)
	}
	temp, err := p.client.ReadRegister(irMotorTemp, modbus.INPUT_REGISTER)
	if err != nil {
		return fail(err)
	}
	r.Running, r.Sensor, r.BottleCount, r.MotorTempC = run, sensor, count, float64(temp)/tempScale
	return r, nil
}
