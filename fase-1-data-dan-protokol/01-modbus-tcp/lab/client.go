package main

import (
	"fmt"
	"log"
	"time"
	"github.com/simonvetter/modbus"
)

func main(){

	// menyiapkan koneksi ke "PLC" simulator
	client, err := modbus.NewClient(&modbus.ClientConfiguration{
		URL : "tcp://localhost:5020",
		Timeout: 1*time.Second,
	})

	if err != nil {
		log.Fatal(err)
	}

	if err = client.Open(); err != nil {
		log.Fatal(err)
	} 

	defer client.Close()


	// Baca holding register alamat 0: jumlah produk
	jumlah, err := client.ReadRegister(0, modbus.HOLDING_REGISTER)

	if err != nil {
		log.Fatal(err)
	}

	fmt.Println("Jumlah Produk", jumlah)

	// baca input register alamat 0: suhu (dikali 10 oleh PLC)
	suhu, err := client.ReadRegister(0, modbus.INPUT_REGISTER)

	if err != nil {
		log.Fatal(err)
	}

	fmt.Printf("Suhu: %.1f C\n", float64(suhu)/10)

	//  Tulis holding register: tambah jumlah produk sebanyak 1
	if err = client.WriteRegister(0, jumlah+1); err != nil {
		log.Fatal(err)
	}
	
	fmt.Println("Jumlah produk ditambah 1")
}