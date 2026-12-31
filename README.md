# Bloodhut

Small machines for agents, in [Blood](https://github.com/anomalyco/blood). A hut starts as a **simulated** shell that takes 13 KB and answers in a fraction of a millisecond. When a command needs more than that, the hut becomes **real Linux**: a virtual machine with Debian, Python, Node, git, gcc and Docker, with the same files, in the same folder. The agent doesn't have to choose, and doesn't notice.

> A first version, on Apple silicon only. Nobody has reviewed its security. Don't let strangers in.

## Try it

```sh
vm/setup.sh      # once, about four minutes: a kernel, a Debian disk and the machine monitor
./run.sh         # then open http://localhost:7474
```

You need Blood 0.0.28, LLVM 22 (`brew install llvm@22`), Rust's linker (`rustup`) and the Xcode command line tools.

```sh
curl localhost:7474/huts -d '{"cmd": "echo hello > a.txt; ls"}'                   # a new hut and its first command
curl localhost:7474/huts/ID/run -d '{"cmd": "python3 -c \"print(open(0).read())\" < a.txt"}'
curl localhost:7474/huts/ID/fork -d '{"count": 3}'                                # copies, with the programs that run in it
curl localhost:7474/huts/ID/sleep -X POST                                         # saves its memory and lets go of it
curl "localhost:7474/huts/ID/files?path=a.txt"                                    # PUT writes a file
curl localhost:7474/huts/ID -X DELETE
```

A new hut also takes `files`, `env`, `internet: false` and `only: "linux"`. A command takes `timeout_ms`.

## The one rule

**The simulation says what Linux would say, or it says nothing.** It knows some sixty commands, and of each the options that were compared with Linux. Everything else it leaves: an unknown program or option, an error message, a date, a path outside `/work` and `/tmp`, `$RANDOM`, a very long list. What the script did until then is undone, and Linux does the whole script instead. That is always possible, because a simulated hut can't touch anything but its own files in memory.

`tests/same.py` checks this. It runs scripts in both worlds and compares what they say, how they end, and every file they leave.

## How fast

On an M1 Max, from asking until the first command has answered:

| | half of them within | 95% within |
|---|---:|---:|
| a simulated hut | 0.10 ms | 0.17 ms |
| real Linux, and a machine was waiting | 2.4 ms | 3.6 ms |
| real Linux, and the machine had to be made | 13 ms | 14 ms |
| a simulated hut with 20 files becomes Linux and runs Python | 16 ms | 19 ms |
| a sleeping hut wakes up, with its memory | 6.6 ms | 76 ms |
| a copy of a running hut, with a Python program of some 40 MB in it | 307 ms | 434 ms |
| 100 simulated huts at once | 6.3 ms | 11 ms |
| 100 real Linux huts at once | 225 ms | 301 ms |

After that a command takes 0.08 ms in the simulation. In Linux, bash takes 2.5 ms, Python 7.0 ms and Node 16 ms.

Hosted sandboxes, measured over the internet by others: boat takes 1.1 s and Agent37 2.1 s ([aisandboxbench](https://aisandboxbench.com), read on 31 December 2026). With 100 at once it is 7.2 s and 4.2 s, and 0.04 s for the fastest, Kedge ([ComputeSDK](https://www.computesdk.com/benchmarks/sandboxes/burst-tti), 25 December 2026). Bloodhut has no internet in between here, so this is not a fair race yet.

`bench/speed.py` measures this over HTTP on the same computer, and `bench/memory.py` the memory. A hut takes 13 KB while it is simulated, 21 MB as Linux after one command, and nothing but disk while it sleeps.

## How it works

- **bloodhut** is the front door: the web server, and who lives where. A few machines are always waiting, so that a hut that needs one doesn't.
- **bloodhut-quick** runs eight times and holds the simulated huts. It may read its input and write its output. The compiler refuses the program if any part of it could open a file, a connection or a process. If it crashes or thinks for more than two seconds it is replaced, and its huts are built up again in Linux.
- **Mitosis** makes the machines. Linux boots once and is saved with Python and Node already read in. Every machine is a copy of that moment, and shares its memory until it writes to it.

## What it can't do yet

- **Servers.** Mitosis also runs on x86-64 Linux with KVM, but Bloodhut wasn't tried there. A product needs that first.
- **Security.** Nobody reviewed it. A copy of a machine also has the secrets that were in its memory.
- **More than one processor per machine.** On a Mac, Mitosis then answers 10 ms later.
- About 120 machines at once, which is what macOS allows.
- No terminal programs such as `vim`, no output while a command still runs, and no ports to the outside.
- `find` and `grep -r` list files by name in the simulation. Linux lists them in the order of its disk, which can be any order.

## Where it comes from

The simulated shell is [bloodkit](https://github.com/ilyasakin/bloodkit) by İlyas Akın, with changes; `git log vendor/bloodkit` has them, and `strict.blood` is the largest. The machines are [Mitosis](https://github.com/jackoregankenny/mitosis) by Jack O'Regan Kenny, unchanged. Both are MIT. The idea of several levels under one agent is from Cloudflare's [Project Think](https://blog.cloudflare.com/project-think/). See [THIRD-PARTY.md](THIRD-PARTY.md).
