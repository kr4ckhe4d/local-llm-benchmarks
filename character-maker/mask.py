"""Cuts the figure out of a picture that has a background, on the processor: runs inside the TRELLIS.2 container.
python mask.py PICTURE MASK.png"""
import sys, time; t = time.time()
import torch; from PIL import Image; from torchvision import transforms as V; from transformers import AutoModelForImageSegmentation
torch.set_num_threads(12); m = AutoModelForImageSegmentation.from_pretrained("ZhengPeng7/BiRefNet", revision="e2bf8e4460fc8fa32bba5ea4d94b3233d367b0e4", trust_remote_code=True).float().eval(); im = Image.open(sys.argv[1]).convert("RGB")
with torch.no_grad(): p = m(V.Compose([V.Resize((1024, 1024)), V.ToTensor(), V.Normalize([.485, .456, .406], [.229, .224, .225])])(im)[None])[-1].sigmoid()[0, 0]
V.ToPILImage()(p).resize(im.size).save(sys.argv[2]); print(f"MASK {100 * float((p > .5).float().mean()):.0f}% of the picture is figure, {time.time() - t:.0f} s")
