// A tiny MQTT broker for the lab, so you do not need to install Mosquitto.
// It uses mochi-mqtt, an MQTT v3.1.1 and v5 broker written in Go.
// In a real plant you would run Mosquitto (or another broker) instead.
package main

import (
	"flag"
	"log"
	"os"
	"os/signal"
	"syscall"

	mqtt "github.com/mochi-mqtt/server/v2"
	"github.com/mochi-mqtt/server/v2/hooks/auth"
	"github.com/mochi-mqtt/server/v2/listeners"
)

func main() {
	addr := flag.String("addr", ":1883", "address to listen on (1883 is the standard MQTT port)")
	flag.Parse()

	server := mqtt.New(&mqtt.Options{InlineClient: false})

	// Lab only: accept every client without a password. Never do this on a plant network.
	if err := server.AddHook(new(auth.AllowHook), nil); err != nil {
		log.Fatal(err)
	}

	tcp := listeners.NewTCP(listeners.Config{ID: "tcp1883", Address: *addr})
	if err := server.AddListener(tcp); err != nil {
		log.Fatal(err)
	}

	go func() {
		if err := server.Serve(); err != nil {
			log.Fatal(err)
		}
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop
	server.Close()
}
