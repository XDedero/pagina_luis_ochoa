const enlaces = document.querySelectorAll('.site-nav a[href*="#"]');
const enlacesAncla = document.querySelectorAll('a[href*="#"]');
const botonMenu = document.querySelector('[data-menu-open]');
const dialogoMenu = document.querySelector('[data-menu-dialog]');
const botonCerrarMenu = document.querySelector('[data-menu-close]');
const movimientoReducido = window.matchMedia('(prefers-reduced-motion: reduce)');
const seccionesPortada = new Set(['inicio', 'servicios', 'equipos', 'proyectos', 'sobre-nosotros', 'contacto']);

function cerrarMenu() {
    if (dialogoMenu && dialogoMenu.open) {
        dialogoMenu.close();
    }
}

if (botonMenu && dialogoMenu && botonCerrarMenu) {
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

function obtenerAlturaEncabezado() {
    const encabezado = document.querySelector('.site-header');
    if (!encabezado || getComputedStyle(encabezado).position !== 'sticky') {
        return 0;
    }
    return encabezado.getBoundingClientRect().height;
}

function obtenerDestinoCentrado(seccion) {
    if (seccion.id === 'inicio') {
        return 0;
    }
    const altoEncabezado = obtenerAlturaEncabezado();
    const altoVisible = Math.max(1, window.innerHeight - altoEncabezado);
    const barra = seccion.querySelector('[data-carrusel-barra]');
    const visorAbierto = barra && barra.getAttribute('aria-expanded') === 'true';
    let contenido = seccion.querySelector('.contenedor') || seccion;
    if (seccion.hasAttribute('data-catalogo-seccion')) {
        contenido = visorAbierto
            ? (seccion.querySelector('[data-catalogo-desplegable] > .contenedor') || seccion)
            : (seccion.querySelector('.carrusel-seccion__contenido > .contenedor') || seccion);
    } else if (visorAbierto) {
        contenido = seccion;
    }
    const caja = contenido.getBoundingClientRect();

    let altoBloque = caja.height;
    let topeBloque = caja.top;

    if (!visorAbierto && barra) {
        const cajaBarra = barra.getBoundingClientRect();
        const altoConBarra = caja.bottom - cajaBarra.top;
        if (altoConBarra <= altoVisible - 24) {
            altoBloque = altoConBarra;
            topeBloque = cajaBarra.top;
        }
    }

    const margenSuperior = Math.max(16, (altoVisible - altoBloque) / 2);
    return Math.max(0, window.scrollY + topeBloque - altoEncabezado - margenSuperior);
}

function desplazarASeccion(idSeccion, comportamiento) {
    if (!seccionesPortada.has(idSeccion)) {
        return false;
    }
    const seccion = document.getElementById(idSeccion);
    if (!seccion) {
        return false;
    }
    if (idSeccion === 'equipos') {
        seccion.closest('[data-catalogo-seccion], [data-conmutador-seccion]')?.dispatchEvent(
            new CustomEvent('sacmin:abrir-catalogo', { detail: { panel: 'equipos' } }),
        );
    }
    const destino = idSeccion === 'equipos'
        ? (seccion.closest('[data-conmutador-seccion]') || seccion)
        : seccion;
    const behavior = comportamiento || (movimientoReducido.matches ? 'auto' : 'smooth');
    window.scrollTo({
        top: obtenerDestinoCentrado(destino),
        behavior,
    });
    return true;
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

function seleccionarServicioContacto(servicioId) {
    if (!servicioId) return;
    const selectorServicio = document.querySelector('#contacto select[name="servicio"]');
    if (selectorServicio && [...selectorServicio.options].some(opcion => opcion.value === String(servicioId))) {
        selectorServicio.value = String(servicioId);
        selectorServicio.dispatchEvent(new Event('change', { bubbles: true }));
    }
    const siguienteConServicio = `/?servicio=${encodeURIComponent(servicioId)}#contacto`;
    for (const enlaceAcceso of document.querySelectorAll('#contacto .formulario__acciones-acceso a[href*="next="]')) {
        const url = new URL(enlaceAcceso.href, window.location.origin);
        url.searchParams.set('next', siguienteConServicio);
        enlaceAcceso.href = `${url.pathname}${url.search}`;
    }
}

for (const enlace of enlacesAncla) {
    enlace.addEventListener('click', (evento) => {
        if (enlace.pathname !== window.location.pathname || !enlace.hash) {
            return;
        }
        const idSeccion = enlace.hash.slice(1);
        if (!seccionesPortada.has(idSeccion) || !document.getElementById(idSeccion)) {
            return;
        }
        evento.preventDefault();
        cerrarMenu();
        const servicioId = enlace.dataset.solicitarServicio;
        if (servicioId) {
            seleccionarServicioContacto(servicioId);
        }
        const nuevoDestino = `${enlace.pathname}${enlace.search}${enlace.hash}`;
        if (`${window.location.pathname}${window.location.search}${window.location.hash}` !== nuevoDestino) {
            window.history.pushState(null, '', nuevoDestino);
            actualizarSeccionActiva();
        }
        requestAnimationFrame(() => {
            desplazarASeccion(idSeccion);
        });
    });
}

function centrarSeccionDeUrl() {
    const servicioUrl = new URLSearchParams(window.location.search).get('servicio');
    if (servicioUrl) {
        seleccionarServicioContacto(servicioUrl);
    }
    if (!window.location.hash) {
        return;
    }
    const idSeccion = window.location.hash.slice(1);
    if (seccionesPortada.has(idSeccion)) {
        requestAnimationFrame(() => {
            desplazarASeccion(idSeccion, 'auto');
        });
    }
}

actualizarSeccionActiva();
window.addEventListener('load', centrarSeccionDeUrl);
window.addEventListener('hashchange', actualizarSeccionActiva);
window.addEventListener('popstate', () => {
    actualizarSeccionActiva();
    centrarSeccionDeUrl();
});
