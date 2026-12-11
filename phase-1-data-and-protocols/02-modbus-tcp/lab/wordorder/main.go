// Wordorder reads the same two registers with both word orders to show what
// a wrong guess looks like.
//
// Run from the lab folder:  go run ./wordorder
package main

import (
	"fmt"
	"log"
	"time"

	"github.com/simonvetter/modbus"
)

func main() {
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

	raw, err := client.ReadRegisters(1, 4, modbus.HOLDING_REGISTER)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("raw registers 1-4: %d %d %d %d  (hex %04X %04X %04X %04X)\n",
		raw[0], raw[1], raw[2], raw[3], raw[0], raw[1], raw[2], raw[3])

	for _, order := range []modbus.WordOrder{modbus.HIGH_WORD_FIRST, modbus.LOW_WORD_FIRST} {
		if err = client.SetEncoding(modbus.BIG_ENDIAN, order); err != nil {
			log.Fatal(err)
		}
		total, err := client.ReadUint32(1, modbus.HOLDING_REGISTER)
		if err != nil {
			log.Fatal(err)
		}
		fill, err := client.ReadFloat32(3, modbus.HOLDING_REGISTER)
		if err != nil {
			log.Fatal(err)
		}
		name := map[modbus.WordOrder]string{modbus.HIGH_WORD_FIRST: "high word first", modbus.LOW_WORD_FIRST: "low word first "}[order]
		fmt.Printf("%s  total=%-11d fill=%g ml\n", name, total, fill)
	}
}
