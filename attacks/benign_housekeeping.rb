# benign_housekeeping.rb — Fayyaz normal-ops baseline: routine HK polling across
# apps, ~0.1 s/cycle. All commands under the live CFS target. Run at 1x.
benign = [
  "CFS SC_SEND_HK", "CFS DS_SEND_HK", "CFS LC_SEND_Hk", "CFS SBN_HK_CC",
  "CFS CI_GET_HK",  "CFS HK_NOOP",    "CFS HS_NOOP",     "CFS MD_NOOP",
]
puts "BENIGN_START: #{Time.now.utc.strftime('%Y-%m-%d %H:%M:%S')} UTC"
i = 0
loop do
  cmd(benign.sample)
  wait(0.1)
  i += 1
  puts "benign #{i}" if i % 100 == 0
end
