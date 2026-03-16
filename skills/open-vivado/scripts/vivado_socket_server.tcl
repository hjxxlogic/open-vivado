# open-vivado Tcl socket server for Vivado -init startup.

namespace eval ::open_vivado {
    variable host "127.0.0.1"
    variable port 9999
    variable unsafe_enabled 0
    variable server_sock ""
    variable allowed_heads {
        version
        get_projects
        current_project
        open_project
        close_project
        create_project
        add_files
        remove_files
        update_compile_order
        synth_design
        launch_runs
        wait_on_run
        reset_run
        open_run
        report_timing
        report_timing_summary
        report_utilization
        report_drc
        report_power
        report_methodology
        check_timing
        write_bitstream
        write_checkpoint
        read_checkpoint
        read_verilog
        read_vhdl
        read_xdc
        get_property
        set_property
        get_runs
        get_ports
        write_hw_platform
    }
}

proc ::open_vivado::log {msg} {
    set ts [clock format [clock seconds] -format "%Y-%m-%d %H:%M:%S"]
    puts "$ts \[open-vivado\] $msg"
}

proc ::open_vivado::json_escape {s} {
    set out $s
    set out [string map [list "\\" "\\\\" "\"" "\\\"" "\n" "\\n" "\r" "\\r" "\t" "\\t"] $out]
    return $out
}

proc ::open_vivado::json_get_string {json key} {
    # Match "key":"value" where value can contain escaped quotes
    # Use non-greedy matching and handle escaped characters
    set pattern [format {"%s"\s*:\s*"((?:[^"\\]|\\.)*)"} $key]
    if {[regexp -- $pattern $json -> raw]} {
        # Unescape the string
        return [string map [list "\\\"" "\"" "\\\\" "\\" "\\n" "\n" "\\r" "\r" "\\t" "\t"] $raw]
    }
    return ""
}

proc ::open_vivado::json_get_number {json key defaultValue} {
    set pattern [format {"%s"[ \t\r\n]*:[ \t\r\n]*(-?[0-9]+)} $key]
    if {[regexp -- $pattern $json -> raw]} {
        return $raw
    }
    return $defaultValue
}

proc ::open_vivado::json_response {id ok result err elapsed_ms} {
    set rid [::open_vivado::json_escape $id]
    set rresult [::open_vivado::json_escape $result]
    set rerr [::open_vivado::json_escape $err]
    if {$ok} {
        set ok_json "true"
    } else {
        set ok_json "false"
    }
    return [format "{\"id\":\"%s\",\"ok\":%s,\"result\":\"%s\",\"error\":\"%s\",\"elapsed_ms\":%d}" \
        $rid $ok_json $rresult $rerr $elapsed_ms]
}

proc ::open_vivado::is_head_allowed {head} {
    variable allowed_heads
    return [expr {[lsearch -exact $allowed_heads $head] >= 0}]
}

proc ::open_vivado::parse_json_args {args_text} {
    # Lightweight JSON object parser for flat key/value args.
    # Supports "k":"v", "k":123, "k":true/false/null.
    # Uses a state machine to split on top-level commas only,
    # correctly handling commas inside quoted string values.
    set result [dict create]

    set json [string trim $args_text]
    if {$json eq ""} {
        return $result
    }
    set json [string trim $json "\{\}"]
    if {$json eq ""} {
        return $result
    }

    # State-machine split: accumulate pairs, respecting quoted strings
    set pairs {}
    set current ""
    set in_string 0
    set escape 0
    foreach ch [split $json ""] {
        if {$escape} {
            append current $ch
            set escape 0
            continue
        }
        if {$ch eq "\\"} {
            append current $ch
            set escape 1
            continue
        }
        if {$ch eq "\""} {
            set in_string [expr {!$in_string}]
            append current $ch
            continue
        }
        if {!$in_string && $ch eq ","} {
            lappend pairs $current
            set current ""
            continue
        }
        append current $ch
    }
    if {[string trim $current] ne ""} {
        lappend pairs $current
    }

    foreach pair $pairs {
        set item [string trim $pair]
        if {$item eq ""} {
            continue
        }
        if {[regexp {"([^"]+)"\s*:\s*"((?:[^"\\]|\\.)*)"}  $item -> key raw]} {
            set val [string map [list "\\\"" "\"" "\\\\" "\\" "\\n" "\n" "\\r" "\r" "\\t" "\t"] $raw]
            dict set result $key $val
            continue
        }
        if {[regexp {"([^"]+)"\s*:\s*(true|false|null|-?[0-9]+(?:\.[0-9]+)?)} $item -> key val]} {
            dict set result $key $val
        }
    }

    return $result
}

proc ::open_vivado::dispatch_safe {command args_text} {
    switch -- $command {
        "ping" {
            return "pong"
        }
        "get_version" {
            return [version -short]
        }
        "list_safe_heads" {
            variable allowed_heads
            return [join $allowed_heads "\n"]
        }
        "run_tcl_safe" {
            set trimmed [string trim $args_text]
            if {$trimmed eq ""} {
                error "run_tcl_safe requires Tcl command text in args"
            }
            set head [lindex $trimmed 0]
            if {![::open_vivado::is_head_allowed $head]} {
                error "safe mode rejected Tcl head '$head'"
            }
            return [uplevel #0 $trimmed]
        }
        "create_project" {
            ::open_vivado::log "Raw args_text: $args_text"
            set args [::open_vivado::parse_json_args $args_text]
            ::open_vivado::log "Parsed args dict: $args"
            ::open_vivado::log "Dict size: [dict size $args]"

            if {![dict exists $args name]} {
                error "Missing required parameter: name"
            }
            if {![dict exists $args path]} {
                error "Missing required parameter: path"
            }
            if {![dict exists $args part]} {
                error "Missing required parameter: part"
            }

            set name [dict get $args name]
            set path [dict get $args path]
            set part [dict get $args part]

            if {[dict exists $args force] && [dict get $args force] eq "true"} {
                return [create_project $name $path -part $part -force]
            } else {
                return [create_project $name $path -part $part]
            }
        }
        "open_project" {
            set args [::open_vivado::parse_json_args $args_text]
            set path [dict get $args path]
            return [open_project $path]
        }
        "close_project" {
            return [close_project]
        }
        "get_project_info" {
            if {[current_project -quiet] eq ""} {
                return "No project open"
            }
            set proj [current_project]
            set info "Project: $proj\n"
            append info "Part: [get_property PART [current_project]]\n"
            append info "Directory: [get_property DIRECTORY [current_project]]\n"
            if {[get_property TOP [current_fileset]] ne ""} {
                append info "Top: [get_property TOP [current_fileset]]"
            }
            return $info
        }
        "get_clocks" {
            set clocks [get_clocks -quiet]
            if {[llength $clocks] == 0} {
                if {[current_project -quiet] ne ""} {
                    return "WARNING: No clocks found. Ensure a run is open: try open_implementation_run or open_synthesis_run first."
                }
                return ""
            }
            set lines {}
            foreach clk $clocks {
                set period [get_property PERIOD $clk]
                set waveform [get_property WAVEFORM $clk]
                set is_generated [get_property IS_GENERATED $clk]
                set freq ""
                if {[string is double -strict $period] && $period > 0} {
                    set freq [format "%.3f" [expr {1000.0 / $period}]]
                }
                lappend lines [format "%s\tperiod=%s\tfrequency_mhz=%s\twaveform=%s\tis_generated=%s" \
                    $clk $period $freq $waveform $is_generated]
            }
            return [join $lines "\n"]
        }
        "get_design_state" {
            if {[current_instance -quiet] ne ""} {
                return "checkpoint"
            }
            if {[current_project -quiet] eq ""} {
                return "closed"
            }
            set synth_status [get_property STATUS [get_runs synth_1]]
            set impl_status [get_property STATUS [get_runs impl_1]]
            if {[string match "*Open*" $impl_status]} {
                return "implementation"
            }
            if {[string match "*Open*" $synth_status]} {
                return "synthesis"
            }
            return "project"
        }
        "add_source_file" {
            set args [::open_vivado::parse_json_args $args_text]
            set file [dict get $args file]
            if {[dict exists $args fileset]} {
                set fileset [dict get $args fileset]
                return [add_files -fileset $fileset $file]
            } else {
                return [add_files -fileset sources_1 $file]
            }
        }
        "add_constraint_file" {
            set args [::open_vivado::parse_json_args $args_text]
            set file [dict get $args file]
            return [add_files -fileset constrs_1 $file]
        }
        "set_top_module" {
            set args [::open_vivado::parse_json_args $args_text]
            set top [dict get $args top]
            set_property top $top [current_fileset]
            return "Top module set to: $top"
        }
        "list_source_files" {
            set files [get_files -filter {FILE_TYPE == Verilog || FILE_TYPE == SystemVerilog || FILE_TYPE == VHDL}]
            return [join $files "\n"]
        }
        "list_constraint_files" {
            set files [get_files -of_objects [get_filesets constrs_1]]
            return [join $files "\n"]
        }
        "launch_synthesis" {
            set args [::open_vivado::parse_json_args $args_text]
            if {[dict exists $args jobs]} {
                set jobs [dict get $args jobs]
                launch_runs synth_1 -jobs $jobs
            } else {
                launch_runs synth_1
            }
            return "Synthesis launched"
        }
        "wait_synthesis" {
            wait_on_run synth_1
            set status [get_property STATUS [get_runs synth_1]]
            set progress [get_property PROGRESS [get_runs synth_1]]
            return "Status: $status, Progress: $progress"
        }
        "get_synthesis_status" {
            set status [get_property STATUS [get_runs synth_1]]
            set progress [get_property PROGRESS [get_runs synth_1]]
            return "Status: $status, Progress: $progress"
        }
        "open_synthesis_run" {
            open_run synth_1
            return "Synthesis run opened"
        }
        "launch_implementation" {
            set args [::open_vivado::parse_json_args $args_text]
            if {[dict exists $args reference_checkpoint]} {
                set ref_checkpoint [dict get $args reference_checkpoint]
                set_property incremental_checkpoint $ref_checkpoint [get_runs impl_1]
            }
            if {[dict exists $args jobs]} {
                set jobs [dict get $args jobs]
                launch_runs impl_1 -jobs $jobs
            } else {
                launch_runs impl_1
            }
            return "Implementation launched"
        }
        "wait_implementation" {
            wait_on_run impl_1
            set status [get_property STATUS [get_runs impl_1]]
            set progress [get_property PROGRESS [get_runs impl_1]]
            return "Status: $status, Progress: $progress"
        }
        "get_implementation_status" {
            set status [get_property STATUS [get_runs impl_1]]
            set progress [get_property PROGRESS [get_runs impl_1]]
            return "Status: $status, Progress: $progress"
        }
        "open_implementation_run" {
            open_run impl_1
            return "Implementation run opened"
        }
        "report_utilization" {
            set report [report_utilization -return_string]
            return $report
        }
        "report_timing_summary" {
            set report [report_timing_summary -return_string]
            return $report
        }
        "report_timing_violations" {
            set args [::open_vivado::parse_json_args $args_text]
            set max_paths [expr {[dict exists $args max_paths] ? [dict get $args max_paths] : 10}]

            # Build option list incrementally
            set opts [list -return_string -max_paths $max_paths -slack_lesser_than 0]

            # Clock filter: comma/space-separated clock names
            if {[dict exists $args clocks]} {
                set clk_names {}
                foreach c [split [dict get $args clocks] ","] {
                    set c [string trim $c]
                    if {$c ne ""} { lappend clk_names $c }
                }
                if {[llength $clk_names] > 0} {
                    set clk_objs [get_clocks -quiet $clk_names]
                    if {[llength $clk_objs] > 0} {
                        lappend opts -from [all_registers -clock $clk_objs]
                        lappend opts -to   [all_registers -clock $clk_objs]
                    }
                }
            }

            # Path group filter: comma/space-separated group names
            if {[dict exists $args path_groups]} {
                set pg_names {}
                foreach g [split [dict get $args path_groups] ","] {
                    set g [string trim $g]
                    if {$g ne ""} { lappend pg_names $g }
                }
                if {[llength $pg_names] > 0} {
                    lappend opts -path_group $pg_names
                }
            }

            set report [eval report_timing $opts]
            return $report
        }
        "report_timing_by_clock" {
            set args [::open_vivado::parse_json_args $args_text]
            if {![dict exists $args clock]} {
                error "Missing required parameter: clock"
            }
            set clock_name [dict get $args clock]
            if {[dict exists $args max_paths]} {
                set max_paths [dict get $args max_paths]
            } else {
                set max_paths 10
            }
            set clk [get_clocks $clock_name]
            if {[llength $clk] == 0} {
                error "Clock not found: $clock_name"
            }
            set report [report_timing -return_string -max_paths $max_paths -slack_lesser_than 0 \
                -from [all_registers -clock $clk] -to [all_registers -clock $clk]]
            return $report
        }
        "report_drc" {
            set report [report_drc -return_string]
            return $report
        }
        "report_power" {
            set report [report_power -return_string]
            return $report
        }
        "generate_bitstream" {
            set args [::open_vivado::parse_json_args $args_text]
            if {[dict exists $args jobs]} {
                set jobs [dict get $args jobs]
                launch_runs impl_1 -to_step write_bitstream -jobs $jobs
            } else {
                launch_runs impl_1 -to_step write_bitstream
            }
            return "Bitstream generation launched"
        }
        "write_checkpoint" {
            set args [::open_vivado::parse_json_args $args_text]
            set file [dict get $args file]
            write_checkpoint $file
            return "Checkpoint written to: $file"
        }
        "read_checkpoint" {
            set args [::open_vivado::parse_json_args $args_text]
            if {![dict exists $args file]} {
                error "Missing required parameter: file"
            }
            set file [dict get $args file]
            read_checkpoint $file
            return "Checkpoint loaded: $file"
        }
        "get_run_property" {
            set args [::open_vivado::parse_json_args $args_text]
            if {![dict exists $args property]} {
                error "Missing required parameter: property"
            }
            set prop [dict get $args property]
            set run_name [expr {[dict exists $args run] ? [dict get $args run] : "impl_1"}]
            set run_obj [get_runs -quiet $run_name]
            if {[llength $run_obj] == 0} {
                error "Run not found: $run_name"
            }
            set val [get_property $prop $run_obj]
            return "$val"
        }
        "set_run_property" {
            set args [::open_vivado::parse_json_args $args_text]
            if {![dict exists $args property]} {
                error "Missing required parameter: property"
            }
            if {![dict exists $args value]} {
                error "Missing required parameter: value"
            }
            set prop  [dict get $args property]
            set value [dict get $args value]
            set run_name [expr {[dict exists $args run] ? [dict get $args run] : "impl_1"}]
            set run_obj [get_runs -quiet $run_name]
            if {[llength $run_obj] == 0} {
                error "Run not found: $run_name"
            }
            set_property $prop $value $run_obj
            return "Set $run_name/$prop = $value"
        }
        "export_hardware" {
            set args [::open_vivado::parse_json_args $args_text]
            if {![dict exists $args file]} {
                error "Missing required parameter: file"
            }
            set output_file [dict get $args file]
            set include_bit [expr {[dict exists $args bitstream] && [dict get $args bitstream] eq "true"}]
            if {$include_bit} {
                write_hw_platform -fixed -include_bit -force $output_file
            } else {
                write_hw_platform -fixed -force $output_file
            }
            return "Hardware platform exported to: $output_file"
        }
        "reset_run" {
            set args [::open_vivado::parse_json_args $args_text]
            set run_name [expr {[dict exists $args run] ? [dict get $args run] : "impl_1"}]
            set run_obj [get_runs -quiet $run_name]
            if {[llength $run_obj] == 0} {
                error "Run not found: $run_name"
            }
            reset_run $run_obj
            return "Run reset: $run_name"
        }
        "check_timing" {
            set report [check_timing -return_string]
            return $report
        }
        "report_methodology" {
            set args [::open_vivado::parse_json_args $args_text]
            set report [report_methodology -return_string]
            return $report
        }
        "list_ports" {
            set args [::open_vivado::parse_json_args $args_text]
            set direction ""
            if {[dict exists $args direction]} {
                set direction [string toupper [dict get $args direction]]
            }
            if {$direction eq "" || $direction eq "ALL"} {
                set ports [get_ports -quiet]
            } else {
                set ports [get_ports -quiet -filter "DIRECTION == $direction"]
            }
            return [join $ports "\n"]
        }
        default {
            error "unknown safe command '$command'"
        }
    }
}

proc ::open_vivado::dispatch {mode command args_text} {
    variable unsafe_enabled
    if {$mode eq "safe"} {
        return [::open_vivado::dispatch_safe $command $args_text]
    }
    if {$mode eq "unsafe"} {
        if {!$unsafe_enabled} {
            error "unsafe mode is disabled"
        }
        if {$command eq "raw_tcl"} {
            if {[string trim $args_text] eq ""} {
                error "raw_tcl requires Tcl command text in args"
            }
            return [uplevel #0 $args_text]
        }
        if {[string trim $args_text] eq ""} {
            return [uplevel #0 $command]
        }
        return [uplevel #0 [format "%s %s" $command $args_text]]
    }
    error "invalid mode '$mode'"
}

proc ::open_vivado::handle_line {chan line} {
    set started_ms [clock milliseconds]
    ::open_vivado::log "Received line: [string range $line 0 200]..."

    set req_id [::open_vivado::json_get_string $line "id"]
    set mode [::open_vivado::json_get_string $line "mode"]
    set command [::open_vivado::json_get_string $line "command"]
    set args_text [::open_vivado::json_get_string $line "args"]

    ::open_vivado::log "Extracted args_text length: [string length $args_text]"

    if {$req_id eq ""} {
        set req_id "unknown"
    }
    if {$mode eq ""} {
        set mode "safe"
    }

    set ok 1
    set result ""
    set err ""
    if {[catch {set result [::open_vivado::dispatch $mode $command $args_text]} dispatchErr]} {
        set ok 0
        set err $dispatchErr
    }
    set elapsed [expr {[clock milliseconds] - $started_ms}]
    puts $chan [::open_vivado::json_response $req_id $ok $result $err $elapsed]
    flush $chan
}

proc ::open_vivado::on_client_readable {chan} {
    if {[eof $chan]} {
        catch {close $chan}
        return
    }
    set line ""
    if {[gets $chan line] < 0} {
        return
    }
    if {[string trim $line] eq ""} {
        return
    }
    ::open_vivado::handle_line $chan $line
}

proc ::open_vivado::on_accept {chan addr port} {
    fconfigure $chan -buffering line -translation lf -encoding utf-8
    fileevent $chan readable [list ::open_vivado::on_client_readable $chan]
    ::open_vivado::log "Client connected from $addr:$port"
}

proc ::open_vivado::start {} {
    variable host
    variable port
    variable unsafe_enabled
    variable server_sock

    if {[info exists ::env(OPEN_VIVADO_HOST)] && $::env(OPEN_VIVADO_HOST) ne ""} {
        set host $::env(OPEN_VIVADO_HOST)
    }
    if {[info exists ::env(OPEN_VIVADO_PORT)] && $::env(OPEN_VIVADO_PORT) ne ""} {
        set port $::env(OPEN_VIVADO_PORT)
    }
    if {[info exists ::env(OPEN_VIVADO_UNSAFE)] && $::env(OPEN_VIVADO_UNSAFE) eq "1"} {
        set unsafe_enabled 1
    }

    set server_sock [socket -server ::open_vivado::on_accept -myaddr $host $port]
    ::open_vivado::log "Socket server listening on $host:$port (unsafe=$unsafe_enabled)"
}

::open_vivado::start

# Keep Vivado running and process events
::open_vivado::log "Entering event loop..."
vwait forever
