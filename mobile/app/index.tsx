import { useState, useEffect } from "react";
import {
  ScrollView,
  View,
  Text,
  TextInput,
  Button,
  StyleSheet,
  Alert,
} from "react-native";
import * as secure from "expo-secure-store";
const base = process.env.EXPO_PUBLIC_API_URL || "";
type Dashboard = {
  rules: {
    stop: boolean;
    weekends: boolean;
    vacation: boolean;
    unknown: boolean;
    platforms: string[];
    retention_days: number;
  };
  business_status: string;
  provider: string;
  model: string;
  contacts: {
    id: string;
    policy: { excluded: boolean; takeover: boolean; mode: string };
  }[];
  events: {
    contact: string;
    id: string;
    state: string;
    body: { text: string; reply: string; intent: string };
  }[];
  usage: { id: string; attempts: number }[];
};
export default function Home() {
  const [edits, edit] = useState<Record<string, string>>({});
  const [settings, show] = useState(false);
  const [password, set] = useState(""),
    [data, D] = useState<Dashboard>(),
    [tab, T] = useState("Inbox"),
    [error, E] = useState("");
  async function api(path: string, body?: object, retry = true): Promise<any> {
    if (!/^https:\/\/[a-zA-Z0-9.-]+(:\d+)?$/.test(base))
      throw Error(
        "Configure EXPO_PUBLIC_API_URL with the HTTPS server origin.",
      );
    const access = await secure.getItemAsync("access");
    const r = await fetch(base + "/api/v1/" + path, {
      method: body ? "POST" : "GET",
      headers: {
        Authorization: "Bearer " + (access || ""),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });
    if (r.status === 401 && retry && !path.startsWith("auth/")) {
      await save(
        await api(
          "auth/refresh",
          { refresh: await secure.getItemAsync("refresh") },
          false,
        ),
      );
      return api(path, body, false);
    }
    if (!r.ok) throw Error("Request failed: " + r.status);
    return r.json();
  }
  async function save(t: { access: string; refresh: string }) {
    await secure.setItemAsync("refresh", t.refresh);
    await secure.setItemAsync("access", t.access);
  }
  async function run(path = "", body = {}) {
    try {
      E("");
      if (path) {
        const value = await api(path, body);
        if (path === "auth/login") {
          await save(value);
          set("");
        }
      }
      if (path !== "auth/logout") D(await api("dashboard"));
    } catch (e) {
      E(String(e));
    } finally {
      if (path === "auth/logout") {
        D(undefined);
        edit({});
        await secure.deleteItemAsync("refresh");
        await secure.deleteItemAsync("access");
      }
    }
  }
  useEffect(() => {
    secure.getItemAsync("access").then((v) => {
      if (v) run();
    });
  }, []);
  return (
    <ScrollView
      contentContainerStyle={{
        padding: 20,
        paddingTop: 56,
        gap: 14,
        backgroundColor: "#f1f6fa",
        flexGrow: 1,
      }}
    >
      <Text style={{ fontSize: 30, fontWeight: "bold", color: "#153049" }}>
        SocialPilot AI
      </Text>
      <Text>{error || "Your conversations, your rules."}</Text>
      {!data ? (
        <>
          <TextInput
            style={s.card}
            secureTextEntry
            placeholder="Owner password"
            onChangeText={set}
            value={password}
          />
          <Button
            title="Sign in"
            onPress={() => run("auth/login", { password })}
          />
        </>
      ) : (
        <>
          <Text>
            {data.rules.stop ? "Stopped" : "Dry run"} · {data.provider} ·{" "}
            {data.model}
          </Text>
          <Button
            title="Emergency stop"
            color="#b32f45"
            onPress={() => run("automation/emergency-stop")}
          />
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
            {["Inbox", "Drafts", "Contacts", "Usage"].map((x) => (
              <Button
                key={x}
                title={x}
                color={tab === x ? "#095f58" : "#44556a"}
                onPress={() => T(x)}
              />
            ))}
          </View>
          <Text>Telegram business · {data.business_status} · offline</Text>
          <Button
            title="Rules and connections"
            onPress={() => show(!settings)}
          />
          {settings && (
            <View style={s.card}>
              <Text>
                Saving cancels pending drafts. Retention{" "}
                {data.rules.retention_days} days.
              </Text>
              {(["vacation", "weekends", "unknown"] as const).map((k) => (
                <Button
                  key={k}
                  title={k + " · " + (data.rules[k] ? "on" : "off")}
                  onPress={() =>
                    Alert.alert(
                      "Change " + k + "?",
                      "Cancel open drafts and apply?",
                      [
                        { text: "Cancel" },
                        {
                          text: "Save",
                          onPress: () =>
                            run("rules", {
                              ...data.rules,
                              [k]: !data.rules[k],
                            }),
                        },
                      ],
                    )
                  }
                />
              ))}
              {["demo", "telegram", "business", "instagram"].map((k) => (
                <Button
                  key={k}
                  title={
                    k +
                    " · " +
                    (data.rules.platforms.includes(k) ? "allowed" : "blocked")
                  }
                  onPress={() =>
                    Alert.alert("Change offline permission?", k, [
                      { text: "Cancel" },
                      {
                        text: "Save",
                        onPress: () =>
                          run("rules", {
                            ...data.rules,
                            platforms: data.rules.platforms.includes(k)
                              ? data.rules.platforms.filter((x) => x !== k)
                              : [...data.rules.platforms, k],
                          }),
                      },
                    ])
                  }
                />
              ))}
            </View>
          )}
          <Button title="Refresh" onPress={() => run()} />
          {tab === "Contacts" ? (
            data.contacts.map((c) => (
              <View key={c.id} style={s.card}>
                <Text>
                  {c.id} ·{" "}
                  {c.policy.excluded
                    ? "Excluded"
                    : c.policy.takeover
                      ? "Manual"
                      : c.policy.mode}
                </Text>
                <Button
                  title="Take over"
                  onPress={() =>
                    run("contacts/" + c.id, { ...c.policy, takeover: true })
                  }
                />
                <Button
                  title="Exclude"
                  onPress={() =>
                    Alert.alert("Clear stored messages and exclude?", c.id, [
                      { text: "Cancel" },
                      {
                        text: "Exclude",
                        onPress: () =>
                          run("contacts/" + c.id, {
                            ...c.policy,
                            excluded: true,
                          }),
                      },
                    ])
                  }
                />
              </View>
            ))
          ) : tab === "Usage" ? (
            <Text>
              {data.usage
                .map((x) => x.id + " · " + x.attempts + " attempts")
                .join("\n") || "No recorded requests"}
            </Text>
          ) : (
            data.events
              .filter((e) => tab === "Inbox" || e.state === "draft")
              .map((e) => (
                <View key={e.id} style={s.card}>
                  <Text style={{ fontWeight: "bold" }}>
                    {e.contact} · {e.state}
                  </Text>
                  <Text>
                    {e.body.intent} · {e.body.text}
                  </Text>
                  {e.state !== "draft" && <Text>{e.body.reply}</Text>}
                  {e.state === "uncertain" && (
                    <Text>Outcome unknown. Do not resend automatically.</Text>
                  )}
                  {e.state === "draft" && (
                    <>
                      <TextInput
                        accessibilityLabel="Edit proposed reply"
                        multiline
                        maxLength={800}
                        value={edits[e.id] ?? e.body.reply}
                        onChangeText={(text) =>
                          edit((prev) => ({ ...prev, [e.id]: text }))
                        }
                      />
                      <Button
                        disabled={!(edits[e.id] ?? e.body.reply).trim()}
                        title="Approve dry run"
                        onPress={() =>
                          run("approvals/" + e.id, {
                            action: "approve",
                            reply: edits[e.id] ?? e.body.reply,
                          })
                        }
                      />
                      <Button
                        title="Reject"
                        onPress={() =>
                          run("approvals/" + e.id, { action: "reject" })
                        }
                      />
                    </>
                  )}
                </View>
              ))
          )}
          <Button title="Sign out" onPress={() => run("auth/logout")} />
        </>
      )}
    </ScrollView>
  );
}
const s = StyleSheet.create({
  card: { padding: 16, borderRadius: 14, backgroundColor: "#fff", gap: 10 },
});
