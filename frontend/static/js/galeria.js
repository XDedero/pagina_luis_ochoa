const galeriaModal = document.querySelector('#galeria-modal');
const galeriaContenido = galeriaModal.querySelector('.galeria-modal__contenido');
const visorImagen = document.querySelector('#visor-imagen');
const fotoAmpliada = visorImagen.querySelector('.visor-imagen__foto');
const tituloImagen = visorImagen.querySelector('#visor-imagen-titulo');
const botonVisorPrev = visorImagen.querySelector('[data-visor-prev]');
const botonVisorNext = visorImagen.querySelector('[data-visor-next]');

let controlCarruselModal = null;
let listaVisor = [];
let indiceVisor = 0;

function iniciarCarruselModal(contenedor) {
    controlCarruselModal?.detener();
    controlCarruselModal = null;

    const carrusel = contenedor.querySelector('[data-modal-carrusel]');
    if (!carrusel) return null;

    const diapositivas = [...carrusel.querySelectorAll('[data-modal-slide]')];
    if (diapositivas.length <= 1) return null;

    const puntos = [...carrusel.querySelectorAll('[data-modal-ir]')];
    const reducirMovimiento = window.matchMedia('(prefers-reduced-motion: reduce)');
    let indice = 0;
    let temporizador = null;

    function mostrar(nuevoIndice) {
        indice = (nuevoIndice + diapositivas.length) % diapositivas.length;
        diapositivas.forEach((slide, idx) => {
            slide.hidden = idx !== indice;
        });
        puntos.forEach((punto, idx) => {
            punto.classList.toggle('es-activo', idx === indice);
        });
    }

    function programar() {
        clearInterval(temporizador);
        if (reducirMovimiento.matches || visorImagen.open) return;
        temporizador = setInterval(() => mostrar(indice + 1), 4000);
    }

    function pausar() {
        clearInterval(temporizador);
        temporizador = null;
    }

    carrusel.querySelector('[data-modal-prev]')?.addEventListener('click', () => {
        mostrar(indice - 1);
        programar();
    });
    carrusel.querySelector('[data-modal-next]')?.addEventListener('click', () => {
        mostrar(indice + 1);
        programar();
    });
    for (const punto of puntos) {
        punto.addEventListener('click', () => {
            mostrar(Number(punto.dataset.modalIr));
            programar();
        });
    }
    carrusel.addEventListener('pointerenter', pausar);
    carrusel.addEventListener('pointerleave', programar);

    programar();
    controlCarruselModal = {
        irA: mostrar,
        pausar,
        reanudar: programar,
        detener: pausar,
    };
    return controlCarruselModal;
}

function mostrarImagenVisor(nuevoIndice) {
    if (!listaVisor.length) return;
    indiceVisor = (nuevoIndice + listaVisor.length) % listaVisor.length;
    const botonActual = listaVisor[indiceVisor];
    const imagen = botonActual.querySelector('.galeria__imagen');
    tituloImagen.textContent = botonActual.querySelector('.galeria__titulo-foto').textContent;
    fotoAmpliada.src = imagen.currentSrc || imagen.src;
    fotoAmpliada.alt = imagen.alt || '';
    const sinControles = listaVisor.length <= 1;
    if (botonVisorPrev) botonVisorPrev.hidden = sinControles;
    if (botonVisorNext) botonVisorNext.hidden = sinControles;
    controlCarruselModal?.irA(indiceVisor);
}

for (const boton of document.querySelectorAll('[data-galeria]')) {
    boton.addEventListener('click', () => {
        const plantilla = document.getElementById(boton.dataset.galeria);
        galeriaContenido.replaceChildren(plantilla.content.cloneNode(true));
        iniciarCarruselModal(galeriaContenido);
        boton.focus({preventScroll: true});
        galeriaModal.showModal();
        document.documentElement.classList.add('galeria-abierta');
    });
}

galeriaModal.addEventListener('close', () => {
    controlCarruselModal?.detener();
    controlCarruselModal = null;
    listaVisor = [];
    if (!galeriaModal.open) document.documentElement.classList.remove('galeria-abierta');
});

galeriaContenido.addEventListener('click', (evento) => {
    const boton = evento.target.closest('[data-ampliar]');
    if (!boton) return;

    listaVisor = [...galeriaContenido.querySelectorAll('[data-ampliar]')];
    const indice = Math.max(0, listaVisor.indexOf(boton));
    boton.focus({preventScroll: true});
    controlCarruselModal?.pausar();
    mostrarImagenVisor(indice);
    visorImagen.showModal();
});

botonVisorPrev?.addEventListener('click', () => mostrarImagenVisor(indiceVisor - 1));
botonVisorNext?.addEventListener('click', () => mostrarImagenVisor(indiceVisor + 1));

visorImagen.addEventListener('close', () => {
    if (galeriaModal.open) controlCarruselModal?.reanudar();
});

visorImagen.addEventListener('keydown', (evento) => {
    if (evento.key === 'Escape') {
        evento.preventDefault();
        visorImagen.close();
    } else if (evento.key === 'ArrowLeft' && listaVisor.length > 1) {
        evento.preventDefault();
        mostrarImagenVisor(indiceVisor - 1);
    } else if (evento.key === 'ArrowRight' && listaVisor.length > 1) {
        evento.preventDefault();
        mostrarImagenVisor(indiceVisor + 1);
    }
});

for (const modal of [galeriaModal, visorImagen]) {
    let presionoFondo = false;

    modal.addEventListener('pointerdown', (evento) => {
        presionoFondo = evento.target === modal;
    });

    modal.addEventListener('click', (evento) => {
        if (presionoFondo && evento.target === modal) {
            modal.close();
        }
    });
}

document.addEventListener('click', (evento) => {
    const boton = evento.target.closest('[data-alternar-detalles]');
    if (!boton) return;

    const contenedor = boton.closest('[data-contenedor-detalles]');
    if (!contenedor) return;

    const expandir = boton.getAttribute('aria-expanded') !== 'true';
    for (const extra of contenedor.querySelectorAll('[data-caracteristica-extra]')) {
        extra.hidden = !expandir;
    }
    boton.setAttribute('aria-expanded', String(expandir));
    const etiqueta = boton.querySelector('[data-alternar-texto]');
    if (etiqueta) {
        etiqueta.textContent = expandir ? 'Ver menos' : `Ver ${boton.dataset.restantes} más`;
    }
});
