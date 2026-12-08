const enlaces = document.querySelectorAll('.site-nav a[href*="#"]');

function actualizarSeccionActiva() {
    const seccion = window.location.hash || '#inicio';
    for (const enlace of enlaces) {
        if (enlace.pathname === window.location.pathname && enlace.hash === seccion) {
            enlace.setAttribute('aria-current', 'location');
        } else {
            enlace.removeAttribute('aria-current');
        }
    }
}

actualizarSeccionActiva();
window.addEventListener('hashchange', actualizarSeccionActiva);
