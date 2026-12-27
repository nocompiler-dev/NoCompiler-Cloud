// Included in a temporary copy of nocompiler-cli (Cli is a binary-only type).
fn main() {
    use clap::CommandFactory;
    use serde_json::{Value, json};

    fn describe(command: &clap::Command, path: &str, hidden: bool, commands: &mut Value) {
        let mut args = Vec::new();
        for a in command.get_arguments() {
            if matches!(
                a.get_action(),
                clap::ArgAction::Help | clap::ArgAction::Version
            ) {
                continue;
            }
            let mut arg = json!({"name": a.get_long().unwrap_or(a.get_id().as_str())});
            if a.is_positional() {
                arg["positional"] = json!(true);
            }
            if a.is_required_set() {
                arg["required"] = json!(true);
            }
            if a.is_hide_set() {
                arg["hidden"] = json!(true);
            }
            if let Some(short) = a.get_short() {
                arg["short"] = json!(short);
            }
            if let Some(aliases) = a.get_all_aliases() {
                arg["aliases"] = json!(aliases);
            }
            if let Some(names) = a.get_value_names() {
                arg["metavar"] = json!(
                    names
                        .iter()
                        .map(|n| n.as_str())
                        .collect::<Vec<_>>()
                        .join(" ")
                );
            }
            if let Some(help) = a.get_help() {
                arg["help"] = json!(help.to_string());
            }
            if let Some(range) = a.get_num_args() {
                if range.min_values() != 1 || range.max_values() != 1 {
                    arg["min"] = json!(range.min_values());
                    arg["max"] = json!(range.max_values());
                }
            }
            match a.get_action() {
                clap::ArgAction::Set => (),
                clap::ArgAction::Append => arg["action"] = json!("append"),
                clap::ArgAction::SetTrue => arg["action"] = json!("store_true"),
                clap::ArgAction::SetFalse => arg["action"] = json!("store_false"),
                clap::ArgAction::Count => arg["action"] = json!("count"),
                other => panic!("unknown action {other:?}"),
            }
            if a.get_action().takes_values() {
                let possible = a.get_possible_values();
                if !possible.is_empty() {
                    arg["choices"] =
                        json!(possible.iter().map(|v| v.get_name()).collect::<Vec<_>>());
                }
            }
            args.push(arg);
        }
        let mut node = json!({"args": args});
        if let Some(about) = command.get_about() {
            node["about"] = json!(about.to_string());
        }
        if command.get_all_aliases().next().is_some() {
            node["aliases"] = json!(command.get_all_aliases().collect::<Vec<_>>());
        }
        if hidden {
            node["hidden"] = json!(true);
        }
        commands[path] = node;
        for child in command.get_subcommands() {
            if child.get_name() != "help" {
                let sub = format!("{} {}", path, child.get_name());
                describe(
                    child,
                    sub.trim_start(),
                    hidden || child.is_hide_set(),
                    commands,
                );
            }
        }
    }
    let mut cmd = Cli::command();
    cmd.build();
    let mut commands = json!({});
    describe(&cmd, "", false, &mut commands);
    println!("{}", serde_json::to_string_pretty(&commands).unwrap());
}
