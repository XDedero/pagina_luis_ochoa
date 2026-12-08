const duracionCortina = 2000;

for (const seccion of document.querySelectorAll('[data-carrusel-seccion]')) {
    const barra = seccion.querySelector('[data-carrusel-barra]');
    const visor = seccion.querySelector('[data-carrusel-visor]');
    if (!visor) continue;

    const contenido = seccion.querySelector('[data-carrusel-contenido]');
    const ventana = visor.querySelector('.carrusel-seccion__ventana');
    const fotos = [...ventana.querySelectorAll('picture')];
    const proporciones = fotos.map(foto => {
        const imagen = foto.querySelector('img');
        return Number(imagen.getAttribute('height')) / Number(imagen.getAttribute('width'));
    });
    const intervalo = Number(visor.dataset.intervalo);
    const duracionDeslizamiento = Number(visor.dataset.duracionTransicion);
    let anchoSeccion = 0;
    let alturaContenido = 0;
    let alturaDisponible = 0;
    let avanceCortina = 0;
    let destinoCortina = 0;
    let fotogramaCortina = null;
    let rotacion;
    let sesion = 0;
    let visible = 0;
    let indiceSaliente = null;
    let avanceLateral = 0;
    let terminarDeslizamiento = null;

    function alturaFoto(indice) {
        return Math.min(alturaDisponible, anchoSeccion * proporciones[indice]);
    }

    function ajustarAlturas() {
        const alturaActual = alturaFoto(visible);
        const alturaAnterior = indiceSaliente === null ? alturaActual : alturaFoto(indiceSaliente);
        const alturaVentana = alturaAnterior + (alturaActual - alturaAnterior) * avanceLateral;
        ventana.style.setProperty('--altura-ventana', `${alturaVentana}px`);

        // El contenido conserva su altura natural aunque la fila del carrusel cambie.
        if (avanceCortina === 0) {
            seccion.style.removeProperty('--altura-seccion');
        } else {
            const alturaFila = alturaContenido + (alturaVentana - alturaContenido) * avanceCortina;
            seccion.style.setProperty('--altura-seccion', `${alturaFila}px`);
        }
    }

    function medirSeccion() {
        const medidasBarra = barra.getBoundingClientRect();
        anchoSeccion = medidasBarra.width;
        alturaContenido = contenido.getBoundingClientRect().height;
        alturaDisponible = Math.max(1, window.innerHeight - 2 * medidasBarra.height);
        ajustarAlturas();
    }

    function preparar(indice) {
        const imagen = fotos[indice].querySelector('img');
        imagen.loading = 'eager';
        return imagen.decode().then(() => true, () => false);
    }

    function deslizarFotos(indiceAnterior) {
        const anterior = fotos[indiceAnterior];
        const siguiente = fotos[visible];
        indiceSaliente = indiceAnterior;
        avanceLateral = 0;
        ventana.style.setProperty('--avance-lateral', 0);
        anterior.dataset.deslizamiento = 'salida';
        siguiente.dataset.deslizamiento = 'entrada';

        return new Promise(resolve => {
            let fotograma;
            let tiempoAnterior = performance.now();
            let transcurrido = 0;

            terminarDeslizamiento = () => {
                cancelAnimationFrame(fotograma);
                anterior.hidden = true;
                delete anterior.dataset.deslizamiento;
                delete siguiente.dataset.deslizamiento;
                ventana.style.removeProperty('--avance-lateral');
                indiceSaliente = null;
                ajustarAlturas();
                terminarDeslizamiento = null;
                resolve();
            };

            function dibujar(tiempo) {
                // Conserva cuadros intermedios incluso si se retrasa un refresco.
                transcurrido += Math.max(0, Math.min(tiempo - tiempoAnterior, duracionDeslizamiento / 3));
                tiempoAnterior = tiempo;
                const proporcion = Math.min(1, transcurrido / duracionDeslizamiento);
                avanceLateral = proporcion ** 2 * (3 - 2 * proporcion);
                ventana.style.setProperty('--avance-lateral', avanceLateral);
                ajustarAlturas();

                if (proporcion < 1) fotograma = requestAnimationFrame(dibujar);
                else terminarDeslizamiento();
            }

            fotograma = requestAnimationFrame(dibujar);
        });
    }

    function mostrar(indice, deslizar = false) {
        terminarDeslizamiento?.();
        if (visible === indice) return;

        const indiceAnterior = visible;
        fotos[indice].hidden = false;
        visible = indice;

        if (deslizar) return deslizarFotos(indiceAnterior);
        fotos[indiceAnterior].hidden = true;
        ajustarAlturas();
    }

    function programarSiguiente(siguiente, sesionActual, espera = intervalo) {
        if (fotos.length < 2) return;

        const carga = preparar(siguiente);
        rotacion = setTimeout(async () => {
            const cargada = await carga;
            if (sesion !== sesionActual) return;
            const inicio = performance.now();
            if (cargada) await mostrar(siguiente, true);
            if (sesion === sesionActual) {
                const restante = Math.max(0, intervalo - (performance.now() - inicio));
                programarSiguiente((siguiente + 1) % fotos.length, sesionActual, restante);
            }
        }, espera);
    }

    function abierto() {
        return barra.getAttribute('aria-expanded') === 'true';
    }

    function moverCortina(destino, terminar) {
        if (fotogramaCortina !== null) {
            cancelAnimationFrame(fotogramaCortina);
            fotogramaCortina = null;
        }
        destinoCortina = destino;
        const origen = avanceCortina;
        if (origen === destino) {
            terminar();
            return;
        }
        const inicio = performance.now();

        function dibujar(tiempo) {
            const proporcion = Math.min(1, Math.max(0, (tiempo - inicio) / duracionCortina));
            const avance = proporcion ** 3 * (4 - 3 * proporcion);
            avanceCortina = origen + (destino - origen) * avance;
            visor.style.setProperty('--avance-cortina', avanceCortina);
            ajustarAlturas();

            if (proporcion < 1) {
                fotogramaCortina = requestAnimationFrame(dibujar);
            } else {
                fotogramaCortina = null;
                terminar();
            }
        }

        fotogramaCortina = requestAnimationFrame(dibujar);
    }

    function desplegar() {
        if (destinoCortina === 1) return;
        medirSeccion();
        if (avanceCortina === 0) {
            preparar(0);
            mostrar(0);
        }
        visor.dataset.desplegado = '';
        moverCortina(1, fijar);
    }

    function fijar() {
        barra.setAttribute('aria-expanded', 'true');
        visor.setAttribute('aria-hidden', 'false');
        if (contenido.contains(document.activeElement)) barra.focus();
        contenido.inert = true;
        programarSiguiente((visible + 1) % fotos.length, ++sesion);
    }

    function cerrar() {
        if (destinoCortina === 0) return;
        clearTimeout(rotacion);
        sesion++;
        barra.setAttribute('aria-expanded', 'false');
        visor.setAttribute('aria-hidden', 'true');
        contenido.inert = false;
        moverCortina(0, () => {
            terminarDeslizamiento?.();
            delete visor.dataset.desplegado;
        });
    }

    barra.addEventListener('pointerenter', evento => {
        if (evento.pointerType !== 'touch') desplegar();
    });
    barra.addEventListener('pointerleave', evento => {
        if (evento.pointerType !== 'touch' && !abierto()) cerrar();
    });
    barra.addEventListener('click', () => {
        if (destinoCortina === 1) cerrar();
        else desplegar();
    });
    barra.addEventListener('keydown', evento => {
        if (evento.key === 'Escape') cerrar();
    });
    window.addEventListener('resize', medirSeccion);
    if (window.ResizeObserver) new ResizeObserver(medirSeccion).observe(contenido);
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
            if (!abierto()) cerrar();
            else {
                clearTimeout(rotacion);
                sesion++;
                terminarDeslizamiento?.();
            }
        } else if (abierto()) {
            programarSiguiente((visible + 1) % fotos.length, ++sesion);
        }
    });
}
