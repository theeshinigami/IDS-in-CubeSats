# attack_probe.rb — verify physical signatures of EPS-switch and RW-torque attacks.
def ts(label); puts "#{label} #{Time.now.utc.strftime('%H:%M:%S')}"; end

ts("BASELINE_START")
30.times { cmd("GENERIC_ADCS GENERIC_ADCS_NOOP_CC"); wait(1) }

# --- RW torque attack: one valid command, hold, observe wheel/body response ---
ts("RW_TORQUE_ATTACK_START")
cmd("GENERIC_REACTION_WHEEL GENERIC_RW_SET_TORQUE_CC with WHEEL_NUMBER 0, TORQUE 2000")
60.times { wait(1) }                 # hold 60 s, watch for spin-up / tumbling
ts("RW_TORQUE_ATTACK_END")
cmd("GENERIC_REACTION_WHEEL GENERIC_RW_SET_TORQUE_CC with WHEEL_NUMBER 0, TORQUE 0")
30.times { wait(1) }                 # recovery

# --- EPS switch attack: drive all loads ON (max draw), hold, observe power ---
ts("EPS_SWITCH_ATTACK_START")
(0..7).each { |s| cmd("GENERIC_EPS GENERIC_EPS_SWITCH_CC with SWITCH_NUMBER #{s}, STATE ON") }
60.times { wait(1) }
ts("EPS_SWITCH_ATTACK_END")
(0..7).each { |s| cmd("GENERIC_EPS GENERIC_EPS_SWITCH_CC with SWITCH_NUMBER #{s}, STATE OFF") }
ts("PROBE_DONE")
