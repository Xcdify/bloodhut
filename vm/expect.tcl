# Runs one command in the machine, and stops everything if it fails.
proc cmd {c} {
  send "$c && echo do\"\"ne\r"
  expect -brace { "\ndone" {} "mitosis# " { puts "\nFAILED: $c"; exit 1 } timeout { puts "\nTIMED OUT: $c"; exit 1 } eof { exit 1 } }
  expect "mitosis# "
}
