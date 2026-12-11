# 11 · OT security

[← Previous: OPC UA](../10-opc-ua/) · [Curriculum](../../README.md) · [Next: Portfolio project: Mini Line Monitor →](../../project/12-mini-line-monitor/)

In a web app, a security incident usually means leaked data. In a factory it can also mean a machine that starts while someone is reaching into it. This lesson is about defending the bottle line as a software developer: how plants separate office and machine networks, why your first integration should only read, and what the IEC 62443 standard asks for, so that you understand the words in job ads and in a system integrator's design document. Everything here is defensive; the lab builds a small read-only gateway and proves that writes cannot reach the PLC.

![An industrial Ethernet switch mounted in a control cabinet, with eight RJ45 ports and coloured patch cables](images/industrial-ethernet-switch-cabinet.jpg)

*An industrial Ethernet switch (Siemens ESM TP80) inside a control cabinet. Note the status LEDs for each port, the redundant power inputs L1 and L2 at the top, and the colour-coded cables. This box is where the plant network starts; deciding what may pass through it is the subject of this lesson.*

## What you will learn

- [Why OT security is different](#why-ot-security-is-different)
- [Separating IT and OT networks](#separating-it-and-ot-networks)
- [Read-only first](#read-only-first)
- [The IEC 62443 standard](#the-iec-62443-standard)
- [Hands-on lab: a read-only Modbus gateway](#hands-on-lab-a-read-only-modbus-gateway)
- [Common mistakes](#common-mistakes)
- [Check your understanding](#check-your-understanding)
- [Further reading](#further-reading)
- [Image credits](#image-credits)

## Before you start

- Lessons 02 (Modbus TCP) and 10 (OPC UA). You should know what function codes and holding registers are.
- Python 3.12. The proxy uses only the standard library; the test client uses `pymodbus==3.16.2` through [uv](https://docs.astral.sh/uv/).
- The simulator from lesson 09: `../../09-scada-and-hmi/lab/line_sim.py`.

## Why OT security is different

**OT** (operational technology) means the hardware and software that control physical processes: PLCs, HMIs, SCADA, drives. **IT** means the office and business systems: email, ERP, laptops, web apps. They share Ethernet and IP, but they care about different things:

| | IT | OT |
|---|---|---|
| First priority | Confidentiality of data | Safety and availability of the process |
| Typical lifetime | A few years | Often decades |
| Patching | Monthly, automated | Planned shutdowns, after vendor approval |
| Protocols | HTTPS, mostly authenticated | Modbus, Profinet, older protocols with no authentication |
| Cost of a reboot | Some downtime | A stopped line, scrap, possible damage |

Two consequences shape everything below. First, many OT devices cannot defend themselves: Modbus has no login, so anyone who can reach port 502 on a PLC can write a coil. Second, you cannot simply patch or reinstall: the device may be older than the developer and keep running a product line that earns money every minute. So the network has to protect the devices, and software that touches them has to be careful by design.

NIST SP 800-82r3 (*Guide to Operational Technology Security*) is the free reference most of this lesson's rules come from.

## Separating IT and OT networks

### The Purdue model

The **Purdue model** (Purdue Enterprise Reference Architecture) sorts plant systems into levels. It started as a reference model for computer-integrated manufacturing; today it is mostly used to decide where network boundaries go.

| Level | Contains | Bottle line example |
|---|---|---|
| 0 | The physical process and field devices | Light sensor, conveyor motor, filling valve |
| 1 | Basic control | The PLC that counts bottles and runs the conveyor |
| 2 | Supervisory control | SCADA and HMI screens for Line 1 |
| 3 | Site operations | Historian, MES, production scheduling for the plant |
| 4-5 | Business and enterprise | ERP, email, office PCs, the internet |

Most modern architectures add a **Level 3.5, the IT/OT DMZ**. A **DMZ** (demilitarized zone) is a small network between two firewalls that contains only the services both sides need, for example a read-only copy of the historian, a patch server or a remote-access jump host. NIST SP 800-82r3 says that with a DMZ, "any communications between the enterprise level and the operations management level are required to go through services within the DMZ".

![Animation: Purdue levels stacked from Level 0 to Level 4-5 with an IT/DMZ firewall and a DMZ/OT firewall; a Modbus read inside OT is allowed, historian replication and an HTTPS query to the DMZ are allowed, a Modbus write from an office PC and a connection from the DMZ into OT are blocked](images/purdue-dmz-firewall.gif)

*Five flows, each checked at a boundary. Watch the firewall log on the right. Traffic only crosses between neighbouring zones, and IT never reaches a PLC directly.*

### What happens at the boundaries

Firewalls between the levels enforce a short list of allowed flows. NIST SP 800-82r3 recommends that firewall rules "only permit connections between adjacent levels, tiers, or zones", and gives the example of preventing Level 4 devices from talking directly to Levels 2, 1 or 0. It also asks for outbound rules to be as strict as inbound ones. For the bottle line that becomes:

1. SCADA (Level 2) polls the PLC (Level 1) with Modbus inside the OT network. No firewall crossing.
2. The historian (Level 3) pushes a copy of its data to a mirror in the DMZ. The OT side opens the connection, outward.
3. The ERP and your dashboards (Level 4) read from the DMZ mirror over HTTPS. They never connect to Level 3 or below.
4. An office PC trying to reach the PLC is blocked at the first firewall.
5. Nothing in the DMZ may open a connection into OT. If the DMZ is compromised, the attacker is still outside.
6. Remote support goes through the jump host in the DMZ, with multi-factor authentication (NIST lists MFA for remote access to OT among its recommendations), and is logged.

For the strictest boundaries, plants use a **unidirectional gateway** or **data diode**: hardware that physically lets data flow in only one direction, so the OT side can send but nothing can ever come back in. NIST mentions them as an alternative to firewalls.

### Where your backend lives

The *Mini Line Monitor* project in lesson 12 is a typical IT/OT integration: a Go backend, a database and a Next.js dashboard. In a real plant the backend that talks Modbus or OPC UA to the PLC sits at Level 3, and anything users open in a browser sits in the DMZ or in IT, reading from a copy. If someone asks "can the dashboard just connect to the PLC?", the answer is no, and now you know why.

### Why factories do it this way

In flat networks, malware that infects one office laptop can spread to every PLC. Segmentation limits how far an attacker or a mistake can travel, and the DMZ gives both sides one small, monitored place to exchange data. It also makes change management possible: an IT team can patch office PCs monthly without touching the production network.

### The web developer comparison

This is the same idea as a cloud VPC with public and private subnets. Office IT is like the internet-facing tier, the DMZ is like a public subnet with a bastion host and a read replica, and OT is a private subnet that has no route to the internet. Firewall rules are security groups that only allow specific ports from specific sources. The differences: in OT the "private subnet" contains devices without authentication or patches, so the network rules are the main defence rather than one layer of many, and you cannot redeploy a PLC from a Terraform file.

## Read-only first

The rule for a developer joining a factory project: **build features that read before any feature that writes.** Reading a holding register shows a number. Writing a coil can start a conveyor. A wrong write can damage equipment, spoil a batch or injure someone, and unlike a database you cannot roll back a motor that already moved.

### Layers of read-only

You enforce it at more than one level, so a single mistake is not enough to cause harm:

1. **Network.** The firewall only allows your backend to reach the gateway it needs, not every PLC.
2. **Protocol.** Use a server or gateway that cannot write. In lesson 10, the OPC UA server never called `set_writable()`, so every write returned `BadNotWritable`. For Modbus, which has no access control, a **read-only proxy** that only forwards read function codes does the same job.
3. **Credentials.** The account or certificate your app uses has read rights only. OPC UA servers can assign rights per user.
4. **Application.** Write features, when they finally exist, sit behind explicit confirmation, role checks, limits (a speed setpoint can only be between 0.2 and 0.6 m/s) and an audit log of who changed what.
5. **Process.** Writes are designed together with the controls engineer who owns the PLC program, tested on a simulator or a stopped machine, and approved before they go live.

### Modbus function codes: reads and writes

The Modbus application protocol specification defines these public function codes for the four data areas:

| Code | Name | Changes the PLC? |
|---|---|---|
| 1 (0x01) | Read Coils | No |
| 2 (0x02) | Read Discrete Inputs | No |
| 3 (0x03) | Read Holding Registers | No |
| 4 (0x04) | Read Input Registers | No |
| 5 (0x05) | Write Single Coil | Yes |
| 6 (0x06) | Write Single Register | Yes |
| 15 (0x0F) | Write Multiple Coils | Yes |
| 16 (0x10) | Write Multiple Registers | Yes |
| 22 (0x16) | Mask Write Register | Yes |
| 23 (0x17) | Read/Write Multiple Registers | Yes, it also writes |

A read-only proxy therefore allows 1 to 4 and refuses everything else. To refuse, it sends a Modbus **exception response**: the function code plus 0x80, followed by an exception code. Exception code 01 is ILLEGAL FUNCTION, which the specification describes as "not an allowable action for the server". A refused Write Single Coil (0x05) comes back as 0x85 with code 01.

![Animation: a backend sends FC 03 and FC 04 reads through a proxy to the PLC and gets values back; FC 05 and FC 06 writes are stopped at the proxy and answered with 0x85 and 0x86 exception 01, and the PLC values stay unchanged](images/readonly-proxy.gif)

*Reads travel all the way to the PLC and back. Writes stop at the proxy, which answers on the PLC's behalf. The coil and register values in the PLC never change.*

### Why factories do it this way

Production teams trust people who show they understand the risk. A dashboard that only reads cannot stop the line by mistake, so it can be approved quickly. Write features that come later, with confirmations and limits designed together with the engineers, get approved because the read-only phase earned trust. It is also the principle of least privilege that IEC 62443 lists as a design principle.

### The web developer comparison

It is the same as giving a reporting service a read-only database user, or connecting it to a read replica instead of the primary. Feature flags for write features and an audit log are familiar too. The difference is that in OT the "primary" is a physical machine, so the read-only boundary is enforced by more independent layers than you would bother with for a database.

## The IEC 62443 standard

**ISA/IEC 62443** is a series of international standards for the security of **IACS**, industrial automation and control systems. The ISA Global Cybersecurity Alliance describes an IACS as the people, hardware, software and policies involved in operating an industrial process. It is developed mainly by the ISA99 committee and adopted by both ISA and the IEC, so the content is the same whichever organisation publishes it.

### How the series is organised

The parts are grouped into four families. The part number tells you the family:

| Group | Parts (examples) | Who it is for |
|---|---|---|
| 1 General | 1-1 Terminology, concepts and models | Everyone |
| 2 Policies and procedures | 2-1 Security program requirements for IACS asset owners; 2-3 Patch management; 2-4 Requirements for IACS service providers | Plant owners, integrators |
| 3 System | 3-2 Security risk assessment for system design; 3-3 System security requirements and security levels | Asset owners, integrators, system suppliers |
| 4 Component | 4-1 Secure product development lifecycle; 4-2 Technical security requirements for IACS components | Product vendors |

As a developer who builds software for a plant, 3-2 and 3-3 describe the design you will fit into. If you build a product for many plants, 4-1 (how you develop) and 4-2 (what the component must support) apply to you.

### Zones and conduits

The central idea is the **zone and conduit model** from Part 3-2:

- A **zone** is a grouping of assets that share security requirements, based on risk, criticality, function, location or responsible organisation.
- A **conduit** is a logical grouping of communication channels between two or more zones that share common security requirements.

Every path between zones must go through a defined conduit with its own protection, for example a firewall with an explicit rule set. Part 3-2 also asks for certain assets to be put in their own zones, including safety-related assets, wireless devices, temporarily connected devices and devices connected through external networks.

![Diagram: four zones for the bottle plant (enterprise SL-T 1, plant DMZ SL-T 2, Line 1 control SL-T 2, safety SL-T 3) linked by conduits C1, C2 and C3](images/zones-and-conduits.png)

*Zones and conduits for the bottle plant. The safety PLC gets its own zone with a higher target level. The SL-T values are examples an asset owner might pick after a risk assessment; the standard does not prescribe them.*

### Security levels

A **security level** is the measure of confidence that a zone, conduit or system is free from vulnerabilities and works as intended. Part 3-3 defines four levels by the attacker they must resist:

| Level | Protection against |
|---|---|
| SL 1 | Casual or coincidental violation |
| SL 2 | Intentional violation using simple means, low resources, generic skills, low motivation |
| SL 3 | Intentional violation using sophisticated means, moderate resources, IACS-specific skills, moderate motivation |
| SL 4 | Intentional violation using sophisticated means, extended resources, IACS-specific skills, high motivation |

Three kinds of security level appear in the series:

- **SL-T**, target: what a zone or conduit needs, decided in the risk assessment (Part 3-2);
- **SL-C**, capability: what a system (Part 3-3) or component (Part 4-2) can provide when properly configured;
- **SL-A**, achieved: what is actually in place once the system runs.

Design means choosing products whose SL-C meets the SL-T of their zone, and adding compensating measures where they fall short.

### Foundational requirements

All technical requirements in Parts 3-3 and 4-2 are organised under seven **foundational requirements** (FRs):

| FR | Name | Bottle line example |
|---|---|---|
| FR 1 | Identification and authentication control | Every OPC UA client has its own certificate |
| FR 2 | Use control | The dashboard account can read, not write |
| FR 3 | System integrity | Signed OPC UA messages, verified PLC firmware |
| FR 4 | Data confidentiality | SignAndEncrypt across the DMZ |
| FR 5 | Restricted data flow | Zones, conduits, the DMZ firewall rules |
| FR 6 | Timely response to events | Firewall and login events go to a log that someone watches |
| FR 7 | Resource availability | A flood of requests cannot stop the PLC from controlling the line |

The guide notes that FR 1 and FR 2 together are often called access control.

### Design principles

The ISAGCA overview lists principles that will sound familiar: **secure by design**, **reduce the attack surface** (network segmentation, least function, least privilege) and **defense in depth** (several layers of protection, so one failure is not enough). The read-only layers above are defense in depth applied to one feature.

### Why factories use it

Plants buy equipment from many vendors and hire integrators to connect it. IEC 62443 gives all of them one shared language: an asset owner can write "this zone needs SL 2, components must support 4-2 at SL-C 2", and a vendor can be certified against it. That is why it appears in job ads for IT/OT roles and in tender documents.

### The web developer comparison

It plays a role similar to ISO 27001 or SOC 2 in IT: a framework of requirements and processes, not a product you install. Zones and conduits are close to network segmentation in a threat model, and SL-T is close to choosing a risk tier per service. The difference is the focus: IEC 62443 is written around availability and safety of a physical process, and it covers product development (4-1) as well as operations.

## Hands-on lab: a read-only Modbus gateway

You will put a small proxy between a client and the bottle-line PLC simulator. The proxy forwards function codes 1-4 and answers every other function code itself with exception 01. The code is in [`lab/`](lab/): `readonly_proxy.py` (about 60 lines, standard library only) and `try_proxy.py`.

1. Start the simulator from lesson 09 in the first terminal:

   ```bash
   cd phase-4-scada-and-standards/09-scada-and-hmi/lab
   uv run --with pymodbus==3.16.2 python line_sim.py
   ```

2. Start the proxy in a second terminal. It listens on port 5021 and forwards to 5020:

   ```bash
   cd phase-4-scada-and-standards/11-ot-security/lab
   python3 readonly_proxy.py
   ```

   ```text
   read-only proxy on 127.0.0.1:5021 -> 127.0.0.1:5020
   ```

3. In a third terminal, try reads and writes through the proxy, then read straight from the simulator:

   ```bash
   cd phase-4-scada-and-standards/11-ot-security/lab
   uv run --with pymodbus==3.16.2 python try_proxy.py
   ```

   Output from the run while writing this lesson:

   ```text
   --- through the proxy (port 5021) ---
   read holding register 0 (count)        OK       value 129
   read input register 0 (temp x10)       OK       value 700
   read coil 0 (conveyor run)             OK       value True
   write coil 0 = OFF (stop conveyor)     REFUSED  function code 0x85, exception code 01
   write holding register 0 = 0 (reset)   REFUSED  function code 0x86, exception code 01
   --- straight from the simulator (port 5020) ---
   read coil 0 (conveyor run)             OK       value True
   read holding register 0 (count)        OK       value 129
   ```

   The proxy terminal logs each decision:

   ```text
   ALLOW  127.0.0.1 tid=1 fc=3 (read holding registers)
   ALLOW  127.0.0.1 tid=2 fc=4 (read input registers)
   ALLOW  127.0.0.1 tid=3 fc=1 (read coils)
   BLOCK  127.0.0.1 tid=4 fc=5 (write or unknown) -> exception 01
   BLOCK  127.0.0.1 tid=5 fc=6 (write or unknown) -> exception 01
   ```

   Your count and temperature values depend on where the simulator is in its curve.

4. Read the result. The conveyor coil is still `True` and the count was not reset to 0: the writes never reached the PLC. The client got a correct Modbus exception (0x85 = 0x05 + 0x80), so it fails cleanly instead of timing out.

5. Read `readonly_proxy.py`. The core is three steps per request: read the 7-byte MBAP header, read the rest of the frame using the length field, then check byte 7, the function code, against `ALLOWED`.

6. Think about what this proxy does *not* protect against, and how you would handle each in a real plant:
   - a client that connects to port 5020 directly (answer: the firewall must only allow the proxy host to reach the PLC);
   - a flood of read requests that overloads the PLC (rate limiting, FR 7);
   - anyone on the network reading the values (Modbus has no encryption; OPC UA with SignAndEncrypt across zone boundaries).

## Common mistakes

**`ModbusIOException: Modbus Error: [Input/Output] No response received after 3 retries`** in `try_proxy.py`, while the proxy terminal shows `ConnectionRefusedError: [Errno 111] Connect call failed ('127.0.0.1', 5020)`. The proxy accepted the client but could not reach the simulator. Start `line_sim.py` first.

**`OSError: [Errno 98] error while attempting to bind on address ('127.0.0.1', 5021): address already in use`** when starting the proxy. Something else listens on 5021. Stop it, or change `LISTEN` in the proxy and the port in `try_proxy.py`.

**"Our PLC is safe because it is behind the office firewall."** If the office network can reach the PLC, so can any malware on any office laptop. The PLC needs its own zone, and IT must not reach Levels 0-2 directly.

**Allowing function code 23 because its name starts with "Read".** Read/Write Multiple Registers writes too. Allow-list the read codes; do not block-list write codes.

**Leaving the OPC UA `None` endpoint and anonymous access enabled "for now".** Temporary settings in OT tend to last for years. Remove them as soon as the secure connection works.

## Check your understanding

1. Your Next.js dashboard needs the bottle count. Where should it get the value from in a plant with a DMZ, and why not from the PLC?

   <details>
   <summary>Answer</summary>

   From a service in the DMZ, for example the historian mirror or an API on a DMZ server, fed by the OT side. Enterprise and IT systems must not connect to Levels 0-2 directly; the DMZ is the only meeting point, so a compromised IT system cannot reach the PLC.
   </details>

2. A client sends Modbus function code 16 through the read-only proxy. What does it receive, byte by byte after the MBAP header?

   <details>
   <summary>Answer</summary>

   The function code plus 0x80, which is 0x90, then the exception code 0x01 (ILLEGAL FUNCTION). The PLC never sees the request.
   </details>

3. Explain the difference between a zone and a conduit in IEC 62443, using the bottle plant.

   <details>
   <summary>Answer</summary>

   A zone groups assets with the same security requirements, for example the Line 1 control zone with SCADA, PLC and historian. A conduit is the defined set of communication channels between zones, for example C2, the replication path from the control zone to the DMZ, with its firewall rules.
   </details>

4. A vendor says their PLC "is SL 3 certified". Which kind of security level is that, and does it make your zone SL 3?

   <details>
   <summary>Answer</summary>

   It is a capability level (SL-C) of the component under Part 4-2. It does not make the zone SL 3: the achieved level (SL-A) depends on how everything in the zone and its conduits is configured and operated, and it is compared with the target (SL-T) from the risk assessment.
   </details>

5. Name three independent layers that keep a new monitoring app read-only, and what each one stops.

   <details>
   <summary>Answer</summary>

   Network rules (the app host can only reach the gateway, not the PLC), a protocol gateway or server that refuses writes (read-only proxy, OPC UA nodes without write access), and read-only credentials (user rights on the OPC UA server). Application checks and an approval process add more layers. Each one stops writes even if another layer is misconfigured.
   </details>

## Further reading

- [NIST SP 800-82 Rev. 3, Guide to Operational Technology (OT) Security](https://csrc.nist.gov/pubs/sp/800/82/r3/final): segmentation, DMZ, firewall rules, remote access.
- [ISA/IEC 62443 series of standards (ISA)](https://www.isa.org/standards-and-publications/isa-standards/isa-iec-62443-series-of-standards): the list of parts.
- [ISAGCA Quick Start Guide: an overview of ISA/IEC 62443](https://isagca.org/hubfs/2023%20ISA%20Website%20Redesigns/ISAGCA/PDFs/ISAGCA%20Quick%20Start%20Guide%20FINAL.pdf): zones, conduits, security levels and foundational requirements in a few pages.
- [MODBUS Application Protocol Specification V1.1b3](https://www.modbus.org/file/secure/modbusprotocolspecification.pdf): function codes and exception responses.
- [Purdue Enterprise Reference Architecture (Wikipedia)](https://en.wikipedia.org/wiki/Purdue_Enterprise_Reference_Architecture).
- [IEC 62443 (Wikipedia)](https://en.wikipedia.org/wiki/IEC_62443).

## Image credits

The animations and the zones diagram are generated by scripts in [`tools/animations/`](../../tools/animations/): `p4_purdue_firewall.py`, `p4_readonly_proxy.py` and `p4_zones_conduits.py`.

| File | Source | Author | Licence |
|---|---|---|---|
| `industrial-ethernet-switch-cabinet.jpg` | [Siemens ESM TP80.JPG](https://commons.wikimedia.org/wiki/File:Siemens_ESM_TP80.JPG) | Mixabest | Public domain |
