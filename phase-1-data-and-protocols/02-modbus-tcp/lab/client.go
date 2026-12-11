package main

import (
	"fmt"
	"github.com/simonvetter/modbus"
	"log"
	"time"
)

func main() {

	// set up the connection to the simulated "PLC"
	client, err := modbus.NewClient(&modbus.ClientConfiguration{
		URL:     "tcp://localhost:5020",
		Timeout: 1 * time.Second,
	})

	if err != nil {
		log.Fatal(err)
	}

	if err = client.Open(); err != nil {
		log.Fatal(err)
	}

	defer client.Close()

	// read holding register address 0: product count
	count, err := client.ReadRegister(0, modbus.HOLDING_REGISTER)

	if err != nil {
		log.Fatal(err)
	}

	fmt.Println("Product count:", count)

	// read input register address 0: temperature (multiplied by 10 by the PLC)
	temperature, err := client.ReadRegister(0, modbus.INPUT_REGISTER)

	if err != nil {
		log.Fatal(err)
	}

	fmt.Printf("Temperature: %.1f C\n", float64(temperature)/10)

	// write holding register: add 1 to the product count
	if err = client.WriteRegister(0, count+1); err != nil {
		log.Fatal(err)
	}

	fmt.Println("Product count increased by 1")
}
