Original excerpt (templates/enhanced_index.html:842-850)
```
<div id="cometRunInfo" class="mt-2" style="display:none">
    <span class="badge text-bg-secondary">Run ID: <span id="cometRunId"></span></span>
    <span class="badge text-bg-info ms-2">Confidence: <span id="cometConfidence"></span></span>
    <span class="badge text-bg-primary ms-2" id="cometIntentBadge" style="display:none">Intent: <span id="cometIntent"></span></span>
    <span class="badge ms-2" id="cometVerifiedBadge" style="display:none"></span>
    <span class="badge text-bg-warning ms-2" id="cometNowExecBadge" style="display:none">Now Executing: <span id="cometNowExecText"></span></span>
    <span class="badge text-bg-secondary ms-2" id="cometGatingBadge" style="display:none"></span>
</div>
```

Modified excerpt (Phase B Reasoning panel & rewrite button)
```
<div id="cometRunInfo" class="mt-2" style="display:none">
    <span class="badge text-bg-secondary">Run ID: <span id="cometRunId"></span></span>
    <span class="badge text-bg-info ms-2">Confidence: <span id="cometConfidence"></span></span>
    <span class="badge text-bg-primary ms-2" id="cometIntentBadge" style="display:none">Intent: <span id="cometIntent"></span></span>
    <span class="badge ms-2" id="cometVerifiedBadge" style="display:none"></span>
    <span class="badge text-bg-warning ms-2" id="cometNowExecBadge" style="display:none">Now Executing: <span id="cometNowExecText"></span></span>
    <span class="badge text-bg-secondary ms-2" id="cometGatingBadge" style="display:none"></span>
</div>
<div class="mt-2">
  <button class="btn btn-outline-secondary btn-sm" type="button" data-bs-toggle="collapse" data-bs-target="#reasoningPanel" aria-expanded="false" aria-controls="reasoningPanel" id="reasoningToggle" style="display:none">
    Reasoning
  </button>
  <button class="btn btn-outline-primary btn-sm ms-2" id="rewriteBtn" style="display:none">Request Plan Rewrite</button>
  <div class="collapse mt-2" id="reasoningPanel">
    <div class="card card-body">
      <div class="small text-muted">Confidence: <span id="reasoningConfidence">--</span></div>
      <div class="mt-2">
        <h6 class="mb-1">Predicates</h6>
        <ul id="reasoningPredicates" class="small mb-2"></ul>
        <h6 class="mb-1">Reasoning Tree</h6>
        <div id="reasoningTree" class="small"></div>
      </div>
    </div>
  </div>
</div>
```
