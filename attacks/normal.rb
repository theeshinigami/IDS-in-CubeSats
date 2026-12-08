# normal.rb
def ts(l); puts "#{l} #{Time.now.utc.strftime('%H:%M:%S')}"; end
BENIGN = ["GENERIC_ADCS GENERIC_ADCS_NOOP_CC",
          "GENERIC_EPS GENERIC_EPS_NOOP_CC",
          "GENERIC_REACTION_WHEEL GENERIC_RW_NOOP_CC",
          "GENERIC_ADCS GENERIC_ADCS_REQ_HK",
          "GENERIC_EPS GENERIC_EPS_REQ_HK"]
RUN_SECONDS = 350
ts("RUN_START"); t=Time.now+RUN_SECONDS; i=0
while Time.now < t; cmd(BENIGN[i % BENIGN.length]); i+=1; wait(1); end
ts("RUN_DONE")
