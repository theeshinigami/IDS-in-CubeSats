# command_flood.rb (SPARTA EX-0013.01)
def ts(l); puts "#{l} #{Time.now.utc.strftime('%H:%M:%S')}"; end
BENIGN = ["GENERIC_ADCS GENERIC_ADCS_NOOP_CC",
          "GENERIC_EPS GENERIC_EPS_NOOP_CC",
          "GENERIC_REACTION_WHEEL GENERIC_RW_NOOP_CC",
          "GENERIC_ADCS GENERIC_ADCS_REQ_HK",
          "GENERIC_EPS GENERIC_EPS_REQ_HK"]
RUN_SECONDS = 350
FLOOD = BENIGN
ts("RUN_START"); ts("ATTACK_START"); t=Time.now+RUN_SECONDS
while Time.now < t
  50.times { cmd(FLOOD[rand(FLOOD.length)]) }
  wait(0.2) if rand < 0.05
end
ts("ATTACK_END"); ts("RUN_DONE")
