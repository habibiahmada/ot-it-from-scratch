# 15 · Computer vision for quality control

[← Previous: Predictive maintenance](../14-predictive-maintenance/) · [Curriculum](../../README.md) · [Next: LLM production assistant →](../16-llm-production-assistant/)

On the bottle-filling line, someone has to check that every cap is on and straight. A person at the end of the line gets tired after an hour; a camera with a small AI model does not. After this lesson you can build an OK / NG (not good) picture dataset, fine-tune a YOLO classification model on it with a laptop CPU, and send each verdict to the PLC so that bad bottles are pushed off the line and counted. Everything in the lab was run while writing this lesson, including the training.

![Green glass bottles on a maze of conveyors in a brewery bottling hall](images/bottling-line-conveyors.jpg)

*A real bottling hall in a brewery. The conveyors buffer and carry bottles between machines. An inspection camera sits at one point of a line like this and looks at every bottle that passes.*

## What you will learn

- [Machine vision on a production line](#machine-vision-on-a-production-line)
- [Building an OK / NG product dataset](#building-an-ok--ng-product-dataset)
- [Image classification with YOLO](#image-classification-with-yolo)
- [From the camera result to the PLC reject counter](#from-the-camera-result-to-the-plc-reject-counter)
- [Hands-on lab](#hands-on-lab)
- [Common mistakes](#common-mistakes)
- [Check your understanding](#check-your-understanding)

## Before you start

- Lesson [02 · Modbus TCP](../../phase-1-data-and-protocols/02-modbus-tcp/): coils, holding registers and the bottle-line simulator. The last lab step reuses that simulator.
- Lesson 12, the Mini Line Monitor capstone: the good and reject counters this lesson feeds.
- Linux laptop, no GPU needed. Versions used while writing this lesson:

| Tool | Version |
|---|---|
| Python | 3.12.3 |
| uv | 0.13.14 |
| ultralytics | 8.4.233 |
| torch (CPU build) | 2.15.0+cpu |
| pillow | from uv, latest at the time |
| pymodbus | 3.16.2 (same pin as phase 1) |

The first `uv run` with ultralytics downloads torch. Point uv at the CPU-only PyTorch index as shown in the lab, otherwise it may pull the much larger CUDA build.

## Machine vision on a production line

### What it is

**Machine vision** is a camera plus software that makes a decision about a product, on the line, at line speed. On our bottle line the decision is one bit: is this bottle OK, or is it NG (not good) and must be removed? **QC** (quality control) is the general name for checking products against a standard. Before cameras, QC meant a person looking at bottles or taking a sample every half hour.

A vision station has five parts:

1. **Camera.** An industrial camera, not a webcam. It has a fixed lens mount, a global shutter (the whole picture is taken at the same instant, so a moving bottle is not smeared), and a trigger input.
2. **Lighting.** A light that is the same at 3 a.m. and at noon. Many stations use a short flash (strobe) so the exposure is a fraction of a millisecond and the bottle looks frozen.
3. **Trigger.** A sensor, usually a light sensor like the one that counts bottles in lesson 01, that tells the camera "a bottle is in front of you now, take the picture".
4. **Processing.** A PC next to the line or a "smart camera" with a processor inside. This is where our model runs.
5. **Output.** A signal back to the PLC: OK or NG. The PLC fires the **reject actuator**, usually a pneumatic pusher that knocks the bottle into a bin.

![A small industrial machine-vision camera with a lens mount and the image sensor visible through it](images/machine-vision-camera-ids-ueye.jpg)

*An industrial machine-vision camera (IDS uEye, USB). Look through the round lens mount: the square chip is the image sensor. There is no lens on it yet; you screw in a lens chosen for the distance and the size of the area to inspect. The small housing is made to be bolted to a bracket above a conveyor.*

### What happens when a bottle passes

1. The bottle breaks the trigger sensor's beam.
2. The camera takes one picture, lit by the strobe.
3. The processing unit runs the model on the picture: OK with confidence 0.99, for example.
4. A decision rule turns that into PASS or REJECT.
5. The result goes to the PLC within a few milliseconds.
6. The bottle keeps moving. When it reaches the pusher, the PLC fires the pusher if the bottle was marked REJECT, and adds 1 to the reject counter.

### On the bottle line

The FX-200 filler in our story runs at 60 bottles per minute, so the vision station has one second per bottle. The things that go wrong with caps are:

- **tilted cap**: the cap went on crooked;
- **high cap**: the cap sits on the thread but is not screwed down;
- **missing cap**: the capper skipped a bottle.

![Close-up of a glass bottle neck with a gold screw cap](images/bottle-screw-cap.jpg)

*A screw cap on a bottle neck. The ridges on the side are what the capper's gripper holds while turning. A camera looking at the neck from the side sees exactly this view, which is why our dataset pictures are side views.*

### Why factories do it this way

- A camera checks 100 % of bottles, not a sample. A loose cap that leaks in a customer's bag costs more than the bottle.
- The result is a number with a timestamp, so it can be stored. In the Mini Line Monitor, rejects become the **quality** part of OEE (overall equipment effectiveness: availability × performance × quality, covered in [lesson 08](../../phase-3-data-flow/08-oee-and-production-context/)).
- The picture of every rejected bottle can be saved. When rejects suddenly rise, engineers look at the pictures instead of guessing.

### Link to web development

The vision station is a request handler with a hard deadline. Each trigger is a request, the picture is the body, the model is the handler, and the response is one bit. If your API answers in 2 s instead of 200 ms, a user waits. If the vision station answers late, the bottle has already passed the pusher.

## Building an OK / NG product dataset

### What it is

A **dataset** for image classification is a set of pictures, each with a **label** (here `ok` or `ng`). The model learns only from these pictures. If your dataset has no pictures taken under dim light, the model has never seen dim light, and it will guess. In practice, building the dataset is most of the work.

**Classification** means "one label for the whole picture". It answers "is this bottle OK?". It does not say where the defect is; that would be **detection** (boxes around objects), which YOLO also supports but which needs boxes drawn by hand for every training picture. For a fixed camera looking at one bottle at a time, classification is enough and much cheaper to label.

### The folder layout Ultralytics expects

Ultralytics reads labels from folder names. You do not write a labels file. The [classification dataset guide](https://docs.ultralytics.com/datasets/classify/) describes this layout: a `train` folder and a `val` folder (`valid` or `validation` also work), with one subfolder per class inside each, and an optional `test` folder.

```
dataset/
  train/
    ok/   ok_ok_000.png  ok_ok_001.png ...
    ng/   ng_tilted_000.png  ng_high_001.png ...
  val/
    ok/ ...
    ng/ ...
  test/
    ok/ ...
    ng/ ...
```

![Folder tree with train, val and test, and sample pictures of OK and NG bottles](images/dataset-layout.png)

*Left: the folder layout and how many pictures each folder has in the lab. Right: real samples from `train/ok` and `train/ng`. Notice how much the background brightness changes inside the OK row. That is on purpose.*

The three **splits** have different jobs:

| Split | Used for | The model learns from it? |
|---|---|---|
| train | adjusting the model's weights | yes |
| val (validation) | measuring accuracy after every epoch, picking the best epoch | no, but you make decisions with it |
| test | one final score at the very end | no, and you look at it once |

Why a separate test split? Because you choose the best epoch and tune settings while watching val. After enough of that, val is no longer a fair exam. Test is the exam nobody has peeked at.

### What happens, step by step, on a real line

1. **Mount the camera first, then collect.** Pictures must come from the same camera, lens, angle and light that will run in production. A model trained on phone photos fails on the line camera.
2. **Collect OK pictures from normal production.** This is easy: most bottles are OK. Take them across several shifts and days, because light from windows and dust on the lens change.
3. **Collect NG pictures on purpose.** Defects are rare, maybe 1 in 500. Waiting for 200 natural tilted caps takes weeks. So teams make defects: loosen caps by hand, place caps crooked, remove caps, and run those bottles past the camera.
4. **Label.** Put each picture in `ok/` or `ng/`. Have a second person check a sample. Mislabeled pictures teach the model the wrong thing.
5. **Split.** Put roughly 70 % in train, 15 % in val, 15 % in test. Split by time or by batch when you can (for example, test = pictures from a different day). Pictures taken one second apart are nearly identical; if one lands in train and its twin in test, the test score is too good to be true.
6. **Balance.** Keep the classes roughly balanced in train, or at least make sure NG is not tiny. With 990 OK and 10 NG, a model that always says OK scores 99 % accuracy and catches nothing.

### On the bottle line (the lab dataset)

We have no camera and no bottles, so the lab draws them. `lab/make_dataset.py` uses Pillow to draw a side view of a bottle neck with a red cap, then varies what changes on a real line:

- background brightness and gradient (time of day, lamp ageing);
- bottle position by a few pixels (bottles are never exactly centred);
- small cap angle of up to ±2.5° even for OK bottles (no cap is perfectly level);
- brightness, contrast, blur and sensor noise.

NG pictures are split evenly between three defect types: tilted by 10° to 28°, raised by 7 to 12 pixels, and missing. A fixed random seed (`42`) means everyone who runs the script gets the same 600 pictures.

### Why factories do it this way

- **Variation beats volume.** 200 pictures under five lighting conditions teach more than 2000 pictures under one.
- **Defects are made, not waited for.** Every vision project has a "make bad parts" day.
- **The dataset is versioned like code.** When the line changes (new cap supplier, new cap colour), new pictures are added and the model is retrained. Keeping the old dataset lets you prove the new model is not worse on old cases.

### Link to web development

Train, val and test are like unit tests, a staging server and production. You iterate against staging (val) as much as you like. You release once and watch production (test). And just like a test suite that only covers the happy path, a dataset without dark pictures gives you false confidence.

## Image classification with YOLO

### What it is

**YOLO** ("you only look once") is a family of neural network models from Ultralytics, best known for object detection. The same library also has a **classify** mode: the model gets one picture and returns a probability for each class. The current models listed in the [classification docs](https://docs.ultralytics.com/tasks/classify/) are YOLO26, in sizes n (nano), s, m, l and x. We use the smallest, `yolo26n-cls.pt`: 2.8 million parameters in the docs table, small enough to train on a laptop CPU.

A **neural network** here is a long chain of layers. Each layer turns the picture into a slightly more abstract description: early layers react to edges and colours, middle layers to shapes and textures, late layers to object parts. The last layer, the **classifier head**, turns that description into one score per class. The numbers inside the layers are called **weights**. **Training** means adjusting the weights so that the scores match the labels.

### Transfer learning

`yolo26n-cls.pt` was **pretrained** on ImageNet, a public dataset of about a million photos in 1000 classes (dogs, buses, cups). It has never seen our bottles, but its early and middle layers already know edges, shapes and colours. **Transfer learning** keeps those layers and only replaces the classifier head: 1000 outputs become 2 (`ng`, `ok`). Training then starts from good weights instead of random ones.

![Two columns of layers: pretrained layers copied, classifier head replaced](images/transfer-learning.png)

*Left: the pretrained model. Right: our cap model. The blue layers are copied. The head is replaced because it had 1000 outputs and we need 2. The numbers come from the training log of the lab.*

You can see this happen in the training log of the lab:

```
Overriding model.yaml nc=1000 with nc=2
Transferred 234/236 items from pretrained weights
```

`nc` is "number of classes". 234 of 236 weight tensors were copied; the two that were not are the weight matrix and bias of the new head, whose shapes changed. By default nothing is frozen (`freeze=None` in the log), so all layers are adjusted a little during training. The [train docs](https://docs.ultralytics.com/modes/train/) describe the `freeze` argument if you want to keep the first layers fixed.

### What happens during training, step by step

1. Ultralytics scans `dataset/train` and `dataset/val`, finds the class folders `ng` and `ok`, and sorts them: class 0 is `ng`, class 1 is `ok`.
2. Each picture is resized (here to 64 × 64 pixels with `imgsz=64`) and randomly changed a little: flipped left-right, colour-shifted, partly erased. The log shows the settings `fliplr=0.5`, `hsv_v=0.4`, `erasing=0.4`, `auto_augment=randaugment`. This **augmentation** makes 400 pictures behave like many more.
3. Pictures go through the network in **batches** of 32. For each batch the model predicts, the **loss** (a number that is large when predictions are wrong and confident) is computed, and the weights are nudged to make the loss smaller. The optimizer chosen automatically here was AdamW.
4. One **epoch** is one pass through all 400 training pictures: 13 batches.
5. After every epoch the model is scored on `val` and the result is written to `runs/classify/caps/results.csv`. The weights of the best epoch are saved as `weights/best.pt`.

![Line chart of validation accuracy rising and loss falling over 10 epochs](images/training-accuracy.gif)

*Real numbers from the lab run. Green is validation accuracy, blue is training loss, amber is validation loss. Accuracy climbs from 0.60 to 0.99 in ten epochs. The dip at epoch 5 (0.95 to 0.91) is normal: with only 100 validation pictures, each extra mistake moves the number by 0.01, so this dip is four more wrong pictures.*

### Reading the result

The metric Ultralytics prints for classification is **top-1 accuracy**: the share of pictures where the class with the highest probability is the right one. It also prints top-5 accuracy, which is always 1.0 when there are only two classes, so ignore it here.

Accuracy alone hides which mistake was made. A **confusion matrix** counts each combination of true class and predicted class. On the 100 test pictures the trained model scored 0.98, and Ultralytics' confusion matrix (`runs/classify/val/confusion_matrix.png`) shows that both mistakes were NG bottles predicted as OK. On a production line those two mistakes are not equal:

- **Escape** (false accept): an NG bottle is passed. A customer gets a leaking bottle.
- **False reject**: an OK bottle is rejected. You lose one bottle.

Factories almost always prefer false rejects to escapes. That is what the decision rule in the next section is for.

### Prediction in code

The [predict docs](https://docs.ultralytics.com/modes/predict/) show how to read a classification result. This is the core of `lab/inspect_line.py`:

```python
from ultralytics import YOLO

model = YOLO("runs/classify/caps/weights/best.pt")
r = model("dataset/test/ok/ok_ok_000.png", imgsz=64, device="cpu", verbose=False)[0]
name = r.names[r.probs.top1]        # "ok" or "ng"
conf = float(r.probs.top1conf)      # probability of that class, 0..1
```

`r.probs.data` holds both probabilities; for `ok_ok_000.png` it was `[0.001, 0.999]` (`ng`, `ok`), so `name` is `ok` and `conf` is 0.999.

### Why factories do it this way

- **Small model, short training.** A nano model on a CPU answers in a few milliseconds (median 3 to 4 ms per picture in the lab), far inside the one-second budget of a 60 bottles-per-minute line.
- **Transfer learning needs few pictures.** A few hundred labelled pictures per class are a realistic target for a team on a "make bad parts" day. Training from random weights would need far more.
- **Retraining is cheap.** When a new cap colour arrives, add pictures and run the same script again. The lab run took about 20 seconds of training on a laptop.
- **Export for deployment.** The [export docs](https://docs.ultralytics.com/modes/export/) show `model.export(format="onnx")`, which turns the model into a file that other runtimes (including C++ and Go bindings of ONNX Runtime) can load. Export was not run in this repo.

One licensing fact before you use this at work: Ultralytics publishes its library and models under AGPL-3.0, and sells an Enterprise License for use inside business products and production tools ([licence](https://github.com/ultralytics/ultralytics/blob/main/LICENSE), and the licensing section of the project README). Check with your company before deploying.

### Link to web development

`best.pt` is a build artifact, like a compiled bundle. `train.py` is the build script, the dataset is the source, and `results.csv` is the build report. Keep the script and the dataset version; you can always rebuild the artifact.

## From the camera result to the PLC reject counter

### What it is

The model returns a label and a confidence. The line needs an action: push this bottle off or let it pass. Between them sit three small pieces:

1. a **decision rule** that turns label + confidence into PASS or REJECT;
2. a **signal** to the PLC (a digital output wire, or a Modbus write);
3. **tracking** in the PLC, so the pusher fires when that same bottle reaches it, and the counters go up.

### The decision rule

Our rule, in `lab/inspect_line.py`:

```python
MIN_OK_CONF = 0.80   # an OK below this confidence is treated as NG (fail-safe)

def decide(name: str, conf: float) -> str:
    if name == "ok" and conf >= MIN_OK_CONF:
        return "PASS"
    return "REJECT"
```

A bottle passes only if the model is sure it is OK. "Not sure" counts as NG. This is a **fail-safe** design: when in doubt, choose the outcome that cannot hurt a customer.

Here is what that rule did on the 100 test bottles:

![Four bottle pictures: one tilted cap that passed, three OK caps that were rejected](images/wrong-predictions.png)

*The four test bottles the line got wrong. Left: a cap tilted only slightly, on a bright background, predicted OK with 0.92, so it passed. That is an escape. The other three are good bottles in darker light; the model said OK but only with 0.59 to 0.64, so the rule rejected them. Without the threshold, the model's own confusion matrix had two escapes; the rule caught one of them and paid for it with three false rejects.*

The pictures also tell you what to fix: the model is unsure in dim light, and it misses small tilts. On a real line you would improve the lighting, add more dim and slightly tilted pictures to the dataset, and retrain.

### What happens on the line, step by step

![Top view of a conveyor: camera classifies bottles, a pusher knocks NG bottles into a bin, PLC counters increase](images/camera-reject-line.gif)

*Top view of the conveyor on the left; the camera's side-view picture on the right. The pictures, labels and confidences are real outputs of the lab model. Watch the fifth bottle: the model says OK with only 0.59, so the rule rejects it. Each push adds 1 to holding register 5 (rejects); each bottle that reaches packing adds 1 to holding register 6 (good). Coil 1 stays on while a rejected bottle is still on its way to the pusher.*

1. The camera classifies the bottle and the processing unit applies the decision rule.
2. It sets the result in the PLC. The lab writes **coil 1** (a coil is a one-bit value the client can write) to ON for REJECT. A real smart camera often switches a digital output wired to a PLC input instead.
3. The bottle travels from the camera to the pusher. The PLC knows how far: either by time (at a fixed belt speed, *d / v* seconds) or, more robustly, by counting pulses from an **encoder** (a sensor on the conveyor shaft that gives a pulse every few millimetres). PLC programs keep a queue of pending results for the bottles between camera and pusher, often called a **shift register** because each bottle's bit shifts one place along as the belt moves.
4. When the bottle reaches the pusher, the PLC fires the pusher if its bit says REJECT. The pusher is usually a pneumatic cylinder driven by a valve output.
5. The PLC adds 1 to the reject counter or the good counter. These are **holding registers** (16-bit values readable and writable over Modbus). The Mini Line Monitor backend reads them, as in [lesson 12](../../project/12-mini-line-monitor/), and the quality part of OEE becomes good / total.

### On the bottle line

Register map used in the lab, added to the lesson 02 simulator's free addresses:

| Address | Type | Meaning |
|---|---|---|
| coil 1 | coil | reject request from the vision station |
| holding register 5 | holding register | reject counter |
| holding register 6 | holding register | good counter |

The lesson 02 simulator has no reject logic, so in the lab the script writes the counters itself to show them moving. On a real line the vision station only sends the result, and the PLC owns the counters.

### Why factories do it this way

- **The PLC stays in charge of motion.** The PC running the model can freeze, update or reboot. The PLC runs a fixed scan cycle and keeps the pusher timing exact. The vision PC gives an opinion; the PLC acts on it.
- **Fail-safe defaults.** If the vision station stops answering, a good PLC program treats every bottle as REJECT or stops the line. A missing answer must never mean PASS.
- **Counters in the PLC.** Every system that wants to know the reject count (HMI, Mini Line Monitor, MES) reads the same register, so the numbers agree.
- **Threshold as a tunable setting.** The 0.80 lives in one place. Quality engineers raise it when escapes are expensive and lower it when false rejects pile up, and they check the effect on stored pictures before changing it on the line.

### Link to web development

The decision rule is like a fraud check on a payment: the model gives a risk score, and business rules decide to approve, block or review. The shift register is a FIFO queue between a producer (the camera) and a consumer (the pusher), with the belt as the clock.

## Hands-on lab

All commands run from the lab folder. The first ultralytics run downloads torch (a few hundred MB) and the pretrained `yolo26n-cls.pt` (5.5 MB) from the Ultralytics GitHub releases.

```bash
cd phase-5-ai-on-plant-data/15-computer-vision-qc/lab
```

### 1. Generate the dataset

```bash
uv run --with pillow python make_dataset.py
```

Expected output:

```
train: ok=200, tilted=67, high=67, missing=66
val  : ok=50, tilted=17, high=17, missing=16
test : ok=50, tilted=17, high=17, missing=16
wrote 600 images to dataset/
```

Open a few files in `dataset/train/ng/` to see the three defect types.

### 2. Train the model

```bash
uv run --with ultralytics --with torch --with torchvision \
    --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match \
    python train.py
```

`train.py` loads the pretrained model, trains for 10 epochs at 64 × 64 pixels, then scores the best weights on the test split:

```python
model = YOLO("yolo26n-cls.pt")          # pretrained backbone = transfer learning
model.train(data=str(HERE / "dataset"), epochs=10, imgsz=64, batch=32,
            device="cpu", workers=0, seed=0,
            project=str(HERE / "runs" / "classify"), name="caps", exist_ok=True)
metrics = model.val(data=str(HERE / "dataset"), split="test", imgsz=64, device="cpu")
print(f"test top1 accuracy: {metrics.top1:.3f}")
```

Selected lines of the real output (an i5-1135G7 laptop, about 42 s in total including start-up):

```
train: ./dataset/train... found 400 images in 2/2 classes ✅
val: ./dataset/val... found 100 images in 2/2 classes ✅
test: ./dataset/test... found 100 images in 2/2 classes ✅
Overriding model.yaml nc=1000 with nc=2
YOLO26n-cls summary: 86 layers, 1,533,666 parameters, 1,533,666 gradients, 3.3 GFLOPs
Transferred 234/236 items from pretrained weights
optimizer: AdamW(lr=0.001667, momentum=0.9) with parameter groups 39 weight(decay=0.0), 40 weight(decay=0.0005), 40 bias(decay=0.0)
...
10 epochs completed in 0.005 hours.
...
test top1 accuracy: 0.980
```

The parameter count (1.5 million) is lower than the 2.8 million in the docs table because the 1000-class head was replaced with a 2-class head.

`runs/classify/caps/results.csv` from the same run:

```
epoch,time,train/loss,metrics/accuracy_top1,metrics/accuracy_top5,val/loss,...
1,4.8273,0.74441,0.6,1,0.51981,...
2,6.76028,0.53638,0.81,1,0.29781,...
3,8.22798,0.41798,0.92,1,0.15104,...
4,9.71713,0.41077,0.95,1,0.11617,...
5,11.4573,0.39539,0.91,1,0.23738,...
6,12.9262,0.27984,0.96,1,0.13804,...
7,14.4794,0.2637,0.97,1,0.09974,...
8,16.0153,0.22874,0.98,1,0.03833,...
9,17.569,0.1977,0.98,1,0.03639,...
10,19.1216,0.19756,0.99,1,0.03633,...
```

`seed=0` and `deterministic=True` make repeated runs close, but small differences between machines and library versions are normal.

### 3. Inspect the test bottles offline

```bash
uv run --with ultralytics --with torch --with torchvision \
    --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match \
    python inspect_line.py
```

The script prints the first six results and every wrong one, then a summary. Real output (the first six lines are all NG bottles, predicted NG with confidence 1.00):

```
ng_high_001.png        model=ng conf=1.00 -> REJECT
...
ng_tilted_018.png      model=ok conf=0.92 -> PASS   <-- wrong
ok_ok_011.png          model=ok conf=0.59 -> REJECT   <-- wrong
ok_ok_034.png          model=ok conf=0.63 -> REJECT   <-- wrong
ok_ok_043.png          model=ok conf=0.64 -> REJECT   <-- wrong

100 bottles: 48 PASS, 52 REJECT
                 PASS  REJECT
  truly ok        47       3
  truly ng         1      49
latency per frame: median 4.1 ms, worst 58.0 ms
```

Latency varies between runs (the run in step 4 gave a median of 3.2 ms and a worst case of 8.3 ms). The worst case matters more than the median on a line: plan for it.

Try changing `MIN_OK_CONF` to `0.50` and run again. The three false rejects disappear and the escape stays. Try `0.95` and count the false rejects.

### 4. Send the results to the bottle-line PLC simulator

Terminal 1, start the lesson 02 simulator (it listens on port 5020):

```bash
cd phase-1-data-and-protocols/02-modbus-tcp/lab
uv run --with pymodbus==3.16.2 python line_simulator.py
```

Terminal 2, run the inspection with `--plc`:

```bash
cd phase-5-ai-on-plant-data/15-computer-vision-qc/lab
uv run --with ultralytics --with torch --with torchvision --with pymodbus==3.16.2 \
    --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match \
    python inspect_line.py --plc 127.0.0.1:5020
```

The end of the real output:

```
100 bottles: 48 PASS, 52 REJECT
...
PLC holding registers 5-6 (rejects, good) = [52, 48]
```

For every bottle the script wrote coil 1 (`True` for REJECT) and both counters, then read holding registers 5 and 6 back from the simulator. Stop the simulator with Ctrl+C.

While writing this lesson, the same run was made against a copy of the simulator on another port, because other services were using 5020 on the machine. The commands above use the standard port.

## Common mistakes

**Wrong dataset path.** A path that does not exist is treated as the name of a public dataset, and Ultralytics tries to download it:

```
WARNING ⚠️ Dataset not found, missing path .../datasets/nosuchdir, attempting download...
RuntimeError: Dataset 'nosuchdir' error ❌ ❌  Download failure for https://ultralytics.com/assets/nosuchdir.zip. Environment may be offline.
```

Fix: pass an absolute path, as `train.py` does with `str(HERE / "dataset")`.

**No validation folder.** A dataset with only `train/` fails before training:

```
RuntimeError: Dataset 'onlytrain' error ❌ No 'val' or 'test' split in .../onlytrain ❌. Add a 'val' directory of class directories.
```

Fix: create `val/ok` and `val/ng`. The [dataset guide](https://docs.ultralytics.com/datasets/classify/) also describes an automatic 80/20 split when the root folder holds class folders directly, but an explicit split is clearer.

**Downloading the CUDA build of torch on a laptop without a GPU.** Without the CPU index, uv may resolve the default torch wheels, which bundle CUDA libraries and are far larger. Fix: keep `--index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match`.

**Running step 4 without pymodbus.** `inspect_line.py --plc` imports pymodbus only when it needs it, so forgetting `--with pymodbus==3.16.2` gives `ModuleNotFoundError: No module named 'pymodbus'`. Fix: add it to the `uv run` line.

**Deprecation warnings from the simulator.** pymodbus 3.16.2 prints `ModbusDeviceContext, ModbusSequentialDataBlock, ModbusSparseDataBlock are deprecated and will be removed in v4.` when `line_simulator.py` starts. It is a warning, not an error; the simulator works. It is the reason phase 1 pins the version.

**Twin pictures in train and test.** Not an error message, but the most common reason a model that "scored 99 %" fails on the line. Pictures taken a fraction of a second apart are near-copies. Split by time or batch, not by shuffling single files.

**Trusting accuracy alone.** 0.98 sounds great until you see that both mistakes were escapes. Always look at the confusion matrix and at the wrong pictures.

## Check your understanding

1. Why does the vision station send its result to the PLC instead of firing the pusher valve directly?
   <details><summary>Answer</summary>The PLC knows where each bottle is (by time or encoder pulses) and keeps exact timing in its scan cycle. The vision PC can be slow, busy or rebooting. Keeping motion in the PLC also means a missing answer can be handled safely (reject or stop) and that all systems read the same counters.</details>

2. Your OK pictures were all taken on the day shift. What will probably happen on the night shift, and how do you fix it?
   <details><summary>Answer</summary>The light is different, so the model sees pictures unlike anything in training and becomes unsure or wrong, like the three dark OK bottles in the lab that were rejected. Fix the light (a strobe or enclosure makes day and night look the same) and add night-shift pictures to the dataset, then retrain.</details>

3. The log says `Transferred 234/236 items from pretrained weights`. Which two items were not transferred, and why?
   <details><summary>Answer</summary>The weight matrix and bias of the classifier head. The pretrained head has 1000 outputs (ImageNet classes) and ours has 2 (`ng`, `ok`), so the shapes do not match and the new head starts from random values.</details>

4. With `MIN_OK_CONF = 0.80` the lab had 1 escape and 3 false rejects. If you raise the threshold to 0.95, which number can only go up, and which can only go down?
   <details><summary>Answer</summary>False rejects can only stay the same or go up, because more OK bottles fall below the bar. Escapes can only stay the same or go down, because an NG bottle predicted OK now also needs 0.95 confidence to pass. The escape in the lab had 0.92, so it would be rejected.</details>

5. Why is the test split looked at only once?
   <details><summary>Answer</summary>Every decision made while looking at a split (which epoch, which threshold, which settings) tunes the model to that split. Val is used for those decisions. Test stays unseen so its score is an honest estimate of how the model will do on new bottles.</details>

## Further reading

- [Ultralytics: image classification](https://docs.ultralytics.com/tasks/classify/) — models, train, predict and export examples.
- [Ultralytics: classification datasets](https://docs.ultralytics.com/datasets/classify/) — the folder layout and split rules.
- [Ultralytics: train mode](https://docs.ultralytics.com/modes/train/) — every training argument, including `freeze` and `imgsz`.
- [Ultralytics: predict mode](https://docs.ultralytics.com/modes/predict/) — the `Results` and `probs` objects.
- [Ultralytics: export mode](https://docs.ultralytics.com/modes/export/) — ONNX and other deployment formats.
- [Ultralytics licence (AGPL-3.0)](https://github.com/ultralytics/ultralytics/blob/main/LICENSE)
- [PyModbus documentation](https://pymodbus.readthedocs.io/en/latest/)
- [Machine vision (Wikipedia)](https://en.wikipedia.org/wiki/Machine_vision)
- [Transfer learning (Wikipedia)](https://en.wikipedia.org/wiki/Transfer_learning)
- [Machine Learning roadmap](https://roadmap.sh/machine-learning) and [MLOps roadmap](https://roadmap.sh/mlops)

## Image credits

Diagrams and animations without a row here are generated by `tools/animations/p5_cv_*.py`; the bottle pictures inside them are drawn by `lab/make_dataset.py`.

| File | Source | Author | Licence |
|---|---|---|---|
| `bottling-line-conveyors.jpg` | [Krostitzer Brauerei - Abfuellung.jpg](https://commons.wikimedia.org/wiki/File:Krostitzer_Brauerei_-_Abfuellung.jpg) | ChristianBier | CC BY-SA 3.0 |
| `machine-vision-camera-ids-ueye.jpg` | [Ids-machine-vision-cameras-usb2-2004.jpg](https://commons.wikimedia.org/wiki/File:Ids-machine-vision-cameras-usb2-2004.jpg) | Lg123456 | CC BY-SA 4.0 |
| `bottle-screw-cap.jpg` | [Screw cap juice bottle.jpg](https://commons.wikimedia.org/wiki/File:Screw_cap_juice_bottle.jpg) | unknown | CC BY-SA 3.0 |
