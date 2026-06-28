const workflowMeta = {
  'Job Applications': {
    line: 'Likely resume and applicant profile data',
    target: 'LinkedIn / ATS',
    fields: 'skills, work history, contact, education',
    dock: 'LinkedIn, ATS, resumes',
  },
  'Data Entry': {
    line: 'Likely structured record for portal entry',
    target: 'Web Portals',
    fields: 'name, address, account, dates, status',
    dock: 'Records into portals',
  },
  'Government Forms': {
    line: 'Likely identity-heavy public service form data',
    target: 'Government Site',
    fields: 'identity, address, eligibility, documents',
    dock: 'Identity, benefits, permits',
  },
  'Client Intake': {
    line: 'Likely customer onboarding or service intake',
    target: 'Web Portals',
    fields: 'contact, service, preferences, notes',
    dock: 'KYC, healthcare, insurance',
  },
};

const keywordRules = {
  'Job Applications': [
    'resume', 'linkedin', 'ats', 'workday', 'greenhouse', 'lever',
    'job', 'candidate', 'skills', 'education', 'portfolio', 'github',
    'cover letter', 'employment', 'role', 'recruiter',
  ],
  'Data Entry': [
    'record', 'spreadsheet', 'portal', 'crm', 'row', 'database',
    'account number', 'provider', 'utility', 'order', 'submission',
    'invoice', 'customer id', 'copy', 'data entry',
  ],
  'Government Forms': [
    'government', 'permit', 'benefits', 'passport', 'license',
    'ssn', 'social security', 'tax', 'irs', 'public', 'eligibility',
    'agency', 'case number', 'identity',
  ],
  'Client Intake': [
    'patient', 'insurance', 'kyc', 'tenant', 'client', 'intake',
    'onboarding', 'healthcare', 'real estate', 'application packet',
    'service request', 'medical', 'policy',
  ],
};

const state = {
  step: 0,
  workflow: 'Job Applications',
  target: 'LinkedIn / ATS',
  confidence: 89,
  fields: workflowMeta['Job Applications'].fields,
};

const panels = Array.from(document.querySelectorAll('[data-step]'));
const dots = Array.from(document.querySelectorAll('.step-dots span'));
const stepCount = document.getElementById('step-count');
const backButton = document.getElementById('back-button');
const nextButton = document.getElementById('next-button');
const finishTop = document.getElementById('finish-top');
const infoInput = document.getElementById('info-input');
const analyzeButton = document.getElementById('analyze-button');
const reanalyzeButton = document.getElementById('reanalyze-button');
const detectedInline = document.getElementById('detected-inline');
const summaryWorkflow = document.getElementById('summary-workflow');
const summaryLine = document.getElementById('summary-line');
const summaryConfidence = document.getElementById('summary-confidence');
const summaryTarget = document.getElementById('summary-target');
const summaryFields = document.getElementById('summary-fields');

function render() {
  panels.forEach((panel, index) => {
    panel.classList.toggle('is-visible', index === state.step);
  });

  dots.forEach((dot, index) => {
    dot.classList.toggle('is-active', index <= state.step);
  });

  document.querySelectorAll('[data-dock-workflow]').forEach((pill) => {
    pill.classList.toggle('is-active', pill.dataset.dockWorkflow === state.workflow);
  });

  document.querySelectorAll('[data-choice-group="workflow"]').forEach((card) => {
    card.classList.toggle('is-selected', card.dataset.value === state.workflow);
  });

  document.querySelectorAll('[data-choice-group="target"]').forEach((card) => {
    card.classList.toggle('is-selected', card.dataset.value === state.target);
  });

  stepCount.textContent = `${state.step + 1} / 4`;
  backButton.disabled = state.step === 0;
  backButton.style.opacity = state.step === 0 ? '0.42' : '1';
  nextButton.textContent = state.step === 3 ? 'Create workflow' : 'Continue';

  const meta = workflowMeta[state.workflow];
  detectedInline.textContent = state.workflow.toLowerCase();
  summaryWorkflow.textContent = state.workflow;
  summaryLine.textContent = meta.line;
  summaryConfidence.textContent = `${state.confidence}%`;
  summaryTarget.textContent = state.target;
  summaryFields.textContent = state.fields;
}

function setStep(step) {
  state.step = Math.max(0, Math.min(3, step));
  render();
}

function scoreText(text) {
  const lower = text.toLowerCase();
  const scores = {};

  Object.entries(keywordRules).forEach(([workflow, keywords]) => {
    scores[workflow] = keywords.reduce((score, keyword) => {
      return score + (lower.includes(keyword) ? 1 : 0);
    }, 0);
  });

  const sorted = Object.entries(scores).sort((a, b) => b[1] - a[1]);
  const [winner, topScore] = sorted[0];
  const secondScore = sorted[1]?.[1] || 0;
  const confidence = Math.min(96, Math.max(62, 68 + topScore * 7 - secondScore * 3));

  return {
    workflow: topScore > 0 ? winner : 'Data Entry',
    confidence,
  };
}

function analyzeInfo() {
  const result = scoreText(infoInput.value || '');
  state.workflow = result.workflow;
  state.confidence = result.confidence;
  state.target = workflowMeta[state.workflow].target;
  state.fields = workflowMeta[state.workflow].fields;
  render();
}

function selectCard(button) {
  const group = button.dataset.choiceGroup;
  if (!group) return;

  if (group === 'workflow') {
    state.workflow = button.dataset.value;
    state.target = workflowMeta[state.workflow].target;
    state.fields = workflowMeta[state.workflow].fields;
    state.confidence = Math.max(state.confidence, 74);
  }

  if (group === 'target') {
    state.target = button.dataset.value;
  }

  render();
}

document.querySelectorAll('[data-choice-group]').forEach((button) => {
  button.addEventListener('click', () => selectCard(button));
});

document.querySelectorAll('[data-dock-workflow]').forEach((button) => {
  button.addEventListener('click', () => {
    state.workflow = button.dataset.dockWorkflow;
    state.target = workflowMeta[state.workflow].target;
    state.fields = workflowMeta[state.workflow].fields;
    state.confidence = Math.max(state.confidence, 74);
    render();
  });
});

analyzeButton.addEventListener('click', () => {
  analyzeInfo();
  setStep(1);
});

reanalyzeButton.addEventListener('click', () => {
  analyzeInfo();
  setStep(1);
});

backButton.addEventListener('click', () => setStep(state.step - 1));
nextButton.addEventListener('click', () => {
  if (state.step === 0) analyzeInfo();
  if (state.step === 3) {
    nextButton.textContent = 'Opening workspace…';
    finishTop.textContent = 'Saved';
    window.location.href = './app.html';
    return;
  }
  setStep(state.step + 1);
});

finishTop.addEventListener('click', () => {
  analyzeInfo();
  finishTop.textContent = 'Saved';
  window.location.href = './app.html';
});

infoInput.addEventListener('input', analyzeInfo);

render();
