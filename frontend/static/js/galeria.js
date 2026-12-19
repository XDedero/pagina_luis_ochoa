const galeriaModal = document.querySelector('#galeria-modal');
const galeriaContenido = galeriaModal.querySelector('.galeria-modal__contenido');
const visorImagen = document.querySelector('#visor-imagen');
const fotoAmpliada = visorImagen.querySelector('.visor-imagen__foto');
const tituloImagen = visorImagen.querySelector('#visor-imagen-titulo');

let detenerCarruselModal = null;

function iniciarCarruselModal(contenedor) {
    detenerCarruselModal?.();
    detenerCarruselModal = null;

    const carrusel = contenedor.querySelector('[data-modal-carrusel]');
    if (!carrusel) return;

    const diapositivas = [...carrusel.querySelectorAll('[data-modal-slide]')];
    if (diapositivas.length <= 1) return;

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
        if (reducirMovimiento.matches) return;
        temporizador = setInterval(() => mostrar(indice + 1), 4000);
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
    carrusel.addEventListener('pointerenter', () => clearInterval(temporizador));
    carrusel.addEventListener('pointerleave', programar);

    programar();
    detenerCarruselModal = () => {
        clearInterval(temporizador);
        temporizador = null;
    };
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
    detenerCarruselModal?.();
    detenerCarruselModal = null;
    if (!galeriaModal.open) document.documentElement.classList.remove('galeria-abierta');
});

galeriaContenido.addEventListener('click', (evento) => {
    const boton = evento.target.closest('[data-ampliar]');
    if (!boton) return;

    const imagen = boton.querySelector('.galeria__imagen');
    tituloImagen.textContent = boton.querySelector('.galeria__titulo-foto').textContent;
    fotoAmpliada.src = imagen.currentSrc || imagen.src;
    boton.focus({preventScroll: true});
    visorImagen.showModal();
});

visorImagen.addEventListener('keydown', (evento) => {
    if (evento.key === 'Escape') {
        evento.preventDefault();
        visorImagen.close();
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
