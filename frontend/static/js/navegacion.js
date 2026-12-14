const enlaces = document.querySelectorAll('.site-nav a[href*="#"]');
const botonMenu = document.querySelector('[data-menu-open]');
const dialogoMenu = document.querySelector('[data-menu-dialog]');
const botonCerrarMenu = document.querySelector('[data-menu-close]');

if (botonMenu && dialogoMenu && botonCerrarMenu) {
    function cerrarMenu() {
        if (dialogoMenu.open) {
            dialogoMenu.close();
        }
    }

    botonMenu.addEventListener('click', () => {
        dialogoMenu.showModal();
        botonMenu.setAttribute('aria-expanded', 'true');
        botonMenu.setAttribute('aria-label', 'Cerrar men\u00fa de navegaci\u00f3n');
        botonCerrarMenu.focus();
    });

    botonCerrarMenu.addEventListener('click', cerrarMenu);
    dialogoMenu.addEventListener('close', () => {
        botonMenu.setAttribute('aria-expanded', 'false');
        botonMenu.setAttribute('aria-label', 'Abrir men\u00fa de navegaci\u00f3n');
    });
    dialogoMenu.addEventListener('click', (evento) => {
        if (evento.target === dialogoMenu) {
            cerrarMenu();
        }
    });
    dialogoMenu.querySelectorAll('a, button[type="submit"]').forEach((enlace) => {
        enlace.addEventListener('click', cerrarMenu);
    });
    window.matchMedia('(min-width: 44rem)').addEventListener('change', (evento) => {
        if (evento.matches) {
            cerrarMenu();
        }
    });
}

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
