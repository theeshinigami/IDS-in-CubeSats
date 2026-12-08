# attack_probe2.rb — tumbling via control-disable + torque injection
def ts(label); puts "#{label} #{Time.now.utc.strftime('%H:%M:%S')}"; end

ts("BASELINE_START")
30.times { cmd("GENERIC_ADCS GENERIC_ADCS_NOOP_CC"); wait(1) }

ts("ADCS_TUMBLE_ATTACK_START")
cmd("GENERIC_ADCS GENERIC_ADCS_SET_MODE_CC with GNC_MODE PASSIVE")   # disable active control
wait(2)
cmd("GENERIC_REACTION_WHEEL GENERIC_RW_SET_TORQUE_CC with WHEEL_NUMBER 0, TORQUE 5000")  # 0.5 N·m
90.times { wait(1) }                 # hold, watch momentum + body rates grow
ts("ADCS_TUMBLE_ATTACK_END")
cmd("GENERIC_REACTION_WHEEL GENERIC_RW_SET_TORQUE_CC with WHEEL_NUMBER 0, TORQUE 0")
cmd("GENERIC_ADCS GENERIC_ADCS_SET_MODE_CC with GNC_MODE INERTIAL")  # restore
30.times { wait(1) }
ts("PROBE2_DONE")
