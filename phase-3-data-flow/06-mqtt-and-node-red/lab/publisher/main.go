// The gateway: polls the bottle line over Modbus and publishes each value to
// MQTT when it changes ("report by exception").
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"time"

	paho "github.com/eclipse/paho.mqtt.golang"
	"github.com/simonvetter/modbus"
)

const base = "plant1/line1/filler/" // site / line / machine / metric

type reading struct {
	Value any    `json:"value"`
	TS    string `json:"ts"` // time the gateway read the value, UTC
}

func main() {
	plc := flag.String("plc", "tcp://localhost:5020", "Modbus TCP address of the line")
	broker := flag.String("broker", "tcp://localhost:1883", "MQTT broker address")
	flag.Parse()

	// --- Modbus side (same calls as lesson 02) ---
	mb, err := modbus.NewClient(&modbus.ClientConfiguration{URL: *plc, Timeout: time.Second})
	if err != nil {
		log.Fatal(err)
	}
	if err := mb.Open(); err != nil {
		log.Fatal(err)
	}
	defer mb.Close()

	// --- MQTT side ---
	opts := paho.NewClientOptions().
		AddBroker(*broker).
		SetClientID("filler-gateway").
		// Last Will: if this program dies without saying goodbye, the broker
		// publishes "offline" on our behalf.
		SetWill(base+"status", `{"value":"offline"}`, 1, true)
	client := paho.NewClient(opts)
	if t := client.Connect(); t.Wait() && t.Error() != nil {
		log.Fatal(t.Error())
	}
	publish(client, "status", "online", 1)

	last := map[string]any{}
	for range time.Tick(time.Second) {
		count, err1 := mb.ReadRegister(0, modbus.HOLDING_REGISTER)
		temp, err2 := mb.ReadRegister(0, modbus.INPUT_REGISTER)
		run, err3 := mb.ReadCoil(0)
		if err1 != nil || err2 != nil || err3 != nil {
			log.Println("modbus read failed:", err1, err2, err3)
			continue
		}
		now := []struct {
			metric string
			v      any
		}{
			{"running", run},
			{"bottle_count", count},
			{"motor_temp", float64(temp) / 10}, // 452 -> 45.2 °C
		}
		for _, m := range now {
			metric, v := m.metric, m.v
			if last[metric] == v {
				continue // unchanged: send nothing, save bandwidth
			}
			last[metric] = v
			qos := byte(1)
			if metric == "motor_temp" {
				qos = 0 // a lost temperature sample is replaced 1 s later
			}
			publish(client, metric, v, qos)
		}
	}
}

func publish(c paho.Client, metric string, v any, qos byte) {
	payload, _ := json.Marshal(reading{Value: v, TS: time.Now().UTC().Format(time.RFC3339)})
	// retained = true: the broker keeps the last value for late subscribers
	t := c.Publish(base+metric, qos, true, payload)
	t.Wait()
	fmt.Printf("PUB qos=%d %s %s\n", qos, base+metric, payload)
}
