// Conveyor writes coil 0 (the run command) and reads it back.
//
// Run from the lab folder:  go run ./conveyor off   or   go run ./conveyor on
package main

import (
	"fmt"
	"log"
	"os"
	"time"

	"github.com/simonvetter/modbus"
)

func main() {
	if len(os.Args) != 2 || (os.Args[1] != "on" && os.Args[1] != "off") {
		log.Fatal("usage: go run ./conveyor on|off")
	}
	want := os.Args[1] == "on"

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

	// Function code 5 (write single coil). The library sends 0xFF00 for true and 0x0000 for false.
	if err = client.WriteCoil(0, want); err != nil {
		log.Fatal(err)
	}

	// Function code 1 (read coils): check what the PLC actually holds now.
	got, err := client.ReadCoil(0)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("asked conveyor run=%t, coil 0 now reads %t\n", want, got)
}
