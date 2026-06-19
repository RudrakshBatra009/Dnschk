dnschk

I made this because i kept getting "DNS propagation" blamed for stuff that was actually just one resolver caching a stale record. Running dig three times by hand against google's resolver, cloudflare's, and whatever my laptop was using got old fast.

dnschk queries a domain against multiple DNS resolvers at once and tells you if they agree. If google says one IP and cloudflare says another, it flags it instead of you finding out the hard way.

It runs the queries in parallel so it's not slow even with a bunch of resolvers and record types.

⸻

Features

* Query A, AAAA, CNAME, MX, TXT, NS records
* Checks against google, cloudflare, quad9, opendns by default
* Auto-detects and includes your system's configured resolver
* Add your own custom resolvers
* Flags mismatches between resolvers clearly
* Shows query timing with -v
* Works fine for CI / scripts with --fail-on-mismatch
* No external services, just queries DNS directly
* Works on Windows, Linux & macOS

⸻

Usage

Basic Check

dnschk example.com

Check Specific Record Types

dnschk example.com -t A -t MX

Add A Custom Resolver

dnschk example.com --resolver work=10.0.0.1

Skip The Built-in Resolvers

dnschk example.com --no-defaults --resolver custom=4.4.4.4

Skip Local Resolver Detection

dnschk example.com --no-local

Show Timing And Extra Info

dnschk example.com -v

Use In Scripts / CI

dnschk example.com --fail-on-mismatch

Exits with status 2 if any resolvers disagree, so you can catch it before it becomes a support ticket.

Combine Multiple Options

dnschk example.com -t A -t TXT --resolver office=192.168.1.1 -v

⸻

Example Output

dnschk

querying 5 resolvers for 3 record type(s)...

dnschk - example.com

A        [OK]
  google       (8.8.8.8)      93.184.216.34
  cloudflare   (1.1.1.1)      93.184.216.34
  quad9        (9.9.9.9)      93.184.216.34
  opendns      (208.67.222.222)  93.184.216.34
  local        (192.168.1.1)  93.184.216.34

MX       [MISMATCH]
  google       (8.8.8.8)      10 mail.example.com
  cloudflare   (1.1.1.1)      10 mail.example.com
  quad9        (9.9.9.9)      no records
  opendns      (208.67.222.222)  10 mail.example.com
  local        (192.168.1.1)  10 mail.example.com

TXT      [OK]
  google       (8.8.8.8)      no records
  cloudflare   (1.1.1.1)      no records
  quad9        (9.9.9.9)      no records
  opendns      (208.67.222.222)  no records
  local        (192.168.1.1)  no records

⚠ resolvers disagree on at least one record type

⸻

Setup

Needs dnspython:

pip install -r requirements.txt

macOS / Linux

mkdir -p ~/.local/bin
cp dnschk.py ~/.local/bin/dnschk
chmod +x ~/.local/bin/dnschk
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc

Linux with bash: replace ~/.zshrc with ~/.bashrc

⸻

Windows

mkdir C:\tools
copy dnschk.py C:\tools\

Create C:\tools\dnschk.bat:

@echo off
python "%~dp0dnschk.py" %*

Then run:

setx PATH "%PATH%;C:\tools"

and reopen terminal.

⸻

Why I Made This

DNS issues are annoying to debug because everything looks fine from your own machine but broken for someone three hops away on a different resolver. Usually it's a stale cache, a half-finished record change, or a typo that only one resolver picked up before the others.

Instead of opening a terminal and running dig against four different servers by hand every time something looks off, i wanted one command that just checks everywhere at once and tells me where they disagree.