// Subscribes to a topic filter (wildcards allowed) and prints every message.
package main

import (
	"flag"
	"fmt"
	"log"
	"os"
	"os/signal"

	paho "github.com/eclipse/paho.mqtt.golang"
)

func main() {
	broker := flag.String("broker", "tcp://localhost:1883", "MQTT broker address")
	filter := flag.String("topic", "plant1/#", "topic filter, + and # allowed")
	qos := flag.Int("qos", 1, "maximum QoS we want to receive")
	id := flag.String("id", "dashboard", "client id")
	flag.Parse()

	opts := paho.NewClientOptions().AddBroker(*broker).SetClientID(*id)
	client := paho.NewClient(opts)
	if t := client.Connect(); t.Wait() && t.Error() != nil {
		log.Fatal(t.Error())
	}

	handler := func(_ paho.Client, m paho.Message) {
		fmt.Printf("%-34s qos=%d retained=%-5v %s\n", m.Topic(), m.Qos(), m.Retained(), m.Payload())
	}
	if t := client.Subscribe(*filter, byte(*qos), handler); t.Wait() && t.Error() != nil {
		log.Fatal(t.Error())
	}
	fmt.Println("subscribed to", *filter)

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt)
	<-stop
	client.Disconnect(250)
}
