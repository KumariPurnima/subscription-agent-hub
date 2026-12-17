# Customer flow

Which workflow fires at each stage of a subscription.

```mermaid
flowchart TD
    A[Sign-up] --> B[Trial] --> C[Active paid] --> D[Cancelling]
    A -.-> W1[W1: Churn risk<br/>scores daily]
    B -.-> W4[W4: Trial to paid<br/>day 3, day 7, 2 days before end]
    C -.-> W3[W3: Payment recovery<br/>on payment failure]
    C -.-> W5[W5: Upsell<br/>near plan limits]
    C -.-> W6[W6: Refund triage<br/>on refund or dispute]
    D -.-> W2[W2: Retention<br/>offer before exit]
    W1 --> WL[Watchlist and CSM tasks]
    W4 --> SL[Sales lead or conversion offer]
    W2 --> SV[Saved: back to active]
    W2 --> CX[Cancelled]
    CX --> WB[Win-back campaigns, up to 3]
    WB --> RE[Reactivated: welcome back]
    WB --> UN[Unable to convert: suppress outreach]
```

## Cancel path in detail

```mermaid
flowchart TD
    CR[Cancel requested] --> FF[Find favorite features]
    FF --> RC[Classify root cause]
    RC --> OF[Show targeted offer before cancel completes]
    OF -->|accepts| SAVED[Stay subscribed]
    OF -->|declines| CAN[Subscription cancelled]
    CAN --> C1[Win-back campaign 1]
    C1 -->|fails| C2[Campaign 2]
    C2 -->|fails| C3[Campaign 3]
    C3 -->|fails| UTC[Mark unable to convert]
    C1 -->|returns| BACK[Reactivated]
    C2 -->|returns| BACK
    C3 -->|returns| BACK
```

## Payment path

```mermaid
flowchart LR
    F[Payment failed] --> K{Reason}
    K -->|card expired| U[Ask for new card]
    K -->|funds or bank| RT[Recommend retry, needs approval]
    RT -->|3rd failure| HU[Human takes over]
    RT -->|4th failure| SU[Recommend suspension after grace]
    RT -->|paid| OK[Recovered]
    U -->|paid| OK
```
