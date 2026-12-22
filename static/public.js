/* Scroll-based, dependency-free product story, with keyboard controls and reduced-motion support. */
(() => {
  const journey = document.querySelector('.journey');
  const scene = document.querySelector('.journey-scene');
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (journey && scene) {
    const copies = [...journey.querySelectorAll('.stage-copy')];
    const buttons = [...journey.querySelectorAll('[data-go-stage]')];
    const progress = journey.querySelector('.step-progress i');
    const labels = ['CONCEPT', 'ROADMAP', 'COLLABORATION', 'READY TO SHIP'];
    let current = 0, queued = false;
    const sticky = journey.querySelector('.journey-sticky');
    function setStage(index) {
      if (index === current && scene.dataset.scene === String(index)) return;
      current = index;
      scene.dataset.scene = String(index);
      scene.querySelector('.scene-label').textContent = labels[index];
      copies.forEach((copy, i) => copy.classList.toggle('stage-current', i === index));
      buttons.forEach((button, i) => {
        if (i === index) button.setAttribute('aria-current', 'step');
        else button.removeAttribute('aria-current');
      });
      progress.style.width = (index + 1) * 25 + '%';
    }
    function update() {
      queued = false;
      const rect = journey.getBoundingClientRect();
      const distance = Math.max(1, journey.offsetHeight - sticky.offsetHeight);
      const offset = parseFloat(getComputedStyle(sticky).top) || 0;
      const position = Math.max(0, Math.min(1, (offset - rect.top) / distance));
      setStage(Math.min(3, Math.floor(position * 4)));
    }
    function schedule() { if (!queued) { queued = true; requestAnimationFrame(update); } }
    window.addEventListener('scroll', schedule, {passive:true});
    window.addEventListener('resize', schedule, {passive:true});
    buttons.forEach((button, index) => button.addEventListener('click', () => {
      const distance = Math.max(1, journey.offsetHeight - sticky.offsetHeight);
      const offset = parseFloat(getComputedStyle(sticky).top) || 0;
      window.scrollTo({top: window.scrollY + journey.getBoundingClientRect().top - offset + distance * ((index + .12) / 4), behavior:motion.matches?'auto':'smooth'});
      setStage(index);
    }));
    update();
  }
  const move = document.querySelector('#demo-move');
  if (move) {
    let complete = false;
    const task = document.querySelector('#demo-task');
    const original = task.textContent;
    const progress = document.querySelector('#demo-progress');
    const live = document.querySelector('#demo-live');
    move.addEventListener('click', () => {
      complete = !complete;
      document.querySelector('[data-demo-column="' + (complete ? 'done' : 'doing') + '"]').append(task);
      task.textContent = original + (complete ? ' ✓' : '');
      progress.textContent = complete?'2 / 3 done':'1 / 3 done';
      move.textContent = complete?'Reset example ↶':'Complete camera polish ↗';
      live.textContent = complete?'Camera polish moved to Done. Two of three tasks complete.':'Example reset.';
    });
  }
  document.querySelectorAll('[data-password-target]').forEach(button => {
    button.addEventListener('click', () => {
      const field = document.getElementById(button.dataset.passwordTarget);
      const shown = field.type === 'password';
      field.type = shown ? 'text' : 'password';
      button.textContent = shown ? 'Hide' : 'Show';
      button.setAttribute('aria-label', shown ? 'Hide password' : 'Show password');
      button.setAttribute('aria-pressed', String(shown));
    });
  });
})();
