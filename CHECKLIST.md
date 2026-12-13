# Billing-safety checklist (by hand, no keys, no scripts)

Version 0.1.0 (2026-12-12). Provider facts last verified 2026-12-06. Provider screens change often: if a menu name below doesn't
match what you see, look for the closest one, and tell us (see [CORRECTIONS.md](CORRECTIONS.md)).

**This checklist asks you to look at settings and take screenshots. It never asks for an API key, password or card number.
Do not share any of those with anyone, including us.** This is not legal, financial or security advice.

Amounts are in US dollars.

## Words used here

- **Hard cap (hard limit):** a setting that makes the provider *refuse new requests* after a dollar amount. This is the one that protects you.
- **Alert (budget alert):** an email or notification. It does **not** stop anything. Many things called a "budget" are only alerts.
- **Auto-reload / auto top-up / auto-recharge:** the provider charges your card to add credit when your balance runs low. It can quietly cancel the protection of a prepaid balance.
- **Key:** the secret text that lets software use your account. Anyone who gets a copy can spend your money.
- **Scope:** what a limit applies to (the whole account, one project, or one key).

## Do this for every provider you use

- [ ] **1. A hard cap is switched on, at an amount you could afford to lose.** Not an alert. See your provider's section below for where.
- [ ] **2. Auto-reload is off, or has a monthly ceiling you chose.** If you want auto-reload, set the lowest monthly maximum the provider allows.
- [ ] **3. You know whether your cap can rise by itself.** Some providers raise limits automatically as you spend more (see the provider's section).
- [ ] **4. Every key has restrictions and a limit where the provider allows it.** Delete keys nobody uses.
- [ ] **5. Each app or project has its own key.** If one leaks, you can turn off one key and everything else keeps working.
- [ ] **6. Keys are not in places others can see:** public code repositories, web pages, mobile apps, or shared chat. Treat anything shown in a web page as public.
- [ ] **7. Alerts are on as a backup, and the alert email address is a real inbox that more than one person can see.**
- [ ] **8. Two people know where the billing settings are and how to turn a key off quickly.**
- [ ] **9. You took screenshots** of the settings above and saved them with today's date.
- [ ] **10. A calendar reminder** to repeat this checklist every three months and whenever you add a service or a person.

Remember that a cap that exists may still be late. Several providers say spend is tracked with a delay and recorded spend can go over the limit
(see "enforcement lag" in [data/providers.md](data/providers.md)). Pick a cap well below what would hurt.

## Provider sections

Each section lists where to look and what to screenshot. "Documented" means the provider's own page says it; the source links and last-checked date are in
[data/providers.md](data/providers.md). Where we could not confirm something, we say so.

### OpenAI API
- [ ] **Hard limit on:** Organization settings > Limits > Spend. Is a monthly spend limit entered, and is **Enforce a hard limit** switched on? A limit without that switch is not a hard limit. *Screenshot.*
- [ ] **Project level:** Project settings > Limits > Spend. Same check, for each project. *Screenshot.*
- [ ] **Key level:** API keys page. Open each key. Is there a **Monthly spend limit** ("Set hard limit"), or does it say **No limit**? OpenAI documents per-key hard limits. *Screenshot.*
- [ ] **Auto-reload:** Billing page. OpenAI says auto-reload is turned on by default when you set up prepaid billing. Is it on? If so, is a monthly reload limit set? Note: the reload limit only caps automatic *purchases*; it is not a usage limit.
- [ ] **Alerts:** spend alerts are separate and only notify.
- [ ] **Late enforcement:** OpenAI says recorded spend can slightly exceed the limit.

### Anthropic API (Claude Console)
- [ ] **Your own limit:** Spending > Spend limits. Is a monthly limit set below your tier's cap? *Screenshot.*
- [ ] **Your tier's cap:** the same page shows the tier cap (Start $500, Build $1,000, Scale $200,000, per Anthropic's docs). Tiers can rise automatically as you use the API, so your cap can rise without you asking.
- [ ] **Workspaces:** if you use workspaces, check whether each has a limit.
- [ ] **Auto-reload:** Settings > Billing. Is auto-reload on? Anthropic's pages do not state a default.
- [ ] **Alerts:** we could not confirm that notification-only thresholds exist for Console accounts.

### Google Gemini API and Google Cloud
Google has several separate controls. Check all that apply.
- [ ] **AI Studio project spend cap:** AI Studio > Spend > Monthly spend cap. Is a cap set for each project? Google labels this feature experimental and says about 10 minutes of overage is possible. *Screenshot.*
- [ ] **Your tier:** AI Studio > Projects shows each project's Billing Tier. The tier caps are $250, $2,000 and $20,000-$100,000 a month, and Google upgrades tiers **automatically** when you meet the spending and age criteria. Your cap can rise on its own. Note the tier today.
- [ ] **Cloud Billing budgets:** Google Cloud console > Billing > Budgets & alerts. For every budget, is it a **spend cap** budget (it pauses usage) or **alerts-only** (it does not)? Google's own page says alerts-only budgets do not stop usage. Spend caps cover one project and one service, such as the Gemini API, the Vertex AI / Agent Platform API, or Cloud Run. *Screenshot.*
- [ ] **Prepay or postpay:** AI Studio > Billing. If prepay, is auto-reload on, and is the monthly auto-charge limit set?
- [ ] **Keys:** open each API key in the Google Cloud console. Is it restricted to only the services and websites/apps that need it? Reporting in the incident files describes keys made for maps that also worked for Gemini once the Gemini API was enabled in the same project. Use separate projects and keys for maps and AI.
- [ ] **Published apps:** list any app you published from AI Studio or Cloud Run. Check whether its address is public and which key it uses.

### xAI API
- [ ] **Billing > API Credits:** is the **invoiced billing limit** $0 (prepaid only)? A higher number allows postpaid spending up to that limit. *Screenshot.*
- [ ] **Billing > API spend management:** is **auto top-up** on? What is the **maximum total top-ups per month**? *Screenshot.*
- [ ] **Default:** xAI's pages do not state whether auto top-up is on or off by default.

### Perplexity API
- [ ] **No monthly cap was found in the docs.** The balance is the limit: keys are blocked when credits run out.
- [ ] **Billing page:** is **Auto reload** on? If so, the balance is no longer a limit. Consider turning it off and topping up manually. *Screenshot.*
- [ ] Keep the balance small enough that you could afford to lose it.

### OpenRouter
- [ ] **Every key has a credit limit** (Keys page). A key with **no limit** can spend the whole balance including auto top-ups, per OpenRouter's own guidance. *Screenshot.*
- [ ] **Workspace budget** (workspace Budgets settings): daily, weekly, monthly or lifetime limit set? Is **Include BYOK spend** on if you use your own provider keys through OpenRouter? Otherwise that traffic is not counted by the budget.
- [ ] **Credits page:** is auto top-up on? What is the threshold and amount?
- [ ] Shared team keys belonging to the workspace are not covered by individual members' budgets; give each its own credit limit.

### Azure OpenAI / Microsoft Foundry
- [ ] **Cost Management budgets only send alerts.** Microsoft's page says "your consumption isn't stopped". Don't count them as a cap.
- [ ] **Foundry cost controls (preview):** Foundry web app > Manage > Cost > Cost Control. Is any control set to **Block usage**? Is its **end date** in the future (every cost control has one)? Is it on the Foundry **resource** (project controls don't block some chat requests)? *Screenshot.*
- [ ] Remember: it is a preview feature without a service-level agreement; Microsoft doesn't recommend it for production, changes take up to 15 minutes, and a request that can't be checked in time is allowed to run.

### AWS Bedrock
- [ ] **Which kind of account do you have?** Blocking Bedrock with a budget works only from the **management account of an AWS Organization** with service control policies on. Standalone and member accounts get alerts only.
- [ ] **Budgets > AI cost budget:** is **Block Bedrock requests** switched on? Do user/group budgets exist? Those only notify. *Screenshot.*
- [ ] **Permissions:** who and what has Bedrock access? Remove broad "full access" from keys that only need one model. Use roles instead of long-lived keys where you can.
- [ ] **Delay:** reporting says billing data can lag about a day, so alerts and budget actions can fire after the money is spent.

### Mistral AI
- [ ] **Admin Panel > Billing > Limits:** is there an organization limit? workspace, user, or API-key limits? *Screenshot.*
- [ ] **Subscription page:** is the **Monthly overage spending cap** set?
- [ ] **Billing > Credits:** is **Auto Recharge** on? Mistral recommends turning it on; that removes zero balance as a stop.
- [ ] Limits notify by email at 90% and 100%; the limit itself stops requests.

### Groq
- [ ] **Settings > Billing > Limits:** is a monthly limit set? (Paid plans only; needs an organization owner.) One limit covers all keys. *Screenshot.*
- [ ] Add **alert thresholds** (the page suggests 50%, 75%, 90%). They only email.
- [ ] Groq says spend tracking can be 10-15 minutes behind, so leave headroom.

### DeepSeek
- [ ] **No spend cap was found in the docs.** Requests fail with "insufficient balance" when the prepaid balance is gone.
- [ ] Keep the balance small enough that you could afford to lose it. *Screenshot the balance page.*

### Together AI
- [ ] **No account or key spending limit exists yet** (budgets are listed as "coming soon"). The prepaid balance cuts off at $0, with some delay.
- [ ] **Auto-recharge:** is it on? Together says it "does not cap spend". Turning it off for the organization affects every project.
- [ ] **Spend alerts** only notify.
- [ ] Use a separate named key per workload; keys do not have independent spending limits.

### Fireworks AI
- [ ] **Monthly spend limit:** check the value in your account quotas / billing page (or via the command-line tool Fireworks documents). At 100% requests pause (not for Enterprise accounts, whose alerts are informational). *Screenshot.*
- [ ] **Auto Reload:** it is separate from the spend limit and does not change the limit.
- [ ] Note whether your account is prepaid, legacy postpaid or Enterprise; the behavior differs.

### Replicate
- [ ] **Billing page:** is your account on prepaid credit or billed in arrears? *Screenshot.*
- [ ] **No spend limit was found in the docs.** On prepaid credit, new work is prevented at a zero balance, but a prediction can run over (the overage is charged to your card at month end).
- [ ] **Auto reload:** is it on? Replicate describes it as optional. If on, the balance is no longer a limit.

## When something looks wrong

1. Turn off or delete the affected key in the provider's settings.
2. Contact the provider's billing support right away and keep the dates, screenshots and emails.
3. Check the provider's help pages for their fraud or billing-dispute process.
4. Tell your card issuer if charges you didn't make are still happening. Be aware that disputing charges may affect your account with that provider.

(This is general information, not legal or financial advice.)
