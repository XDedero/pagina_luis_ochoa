function cargarFotogramas(url) {
    return new Promise(resolve => {
        const imagen = new Image();
        imagen.onload = () => resolve(imagen);
        imagen.onerror = () => resolve(null);
        imagen.src = url;
    });
}

async function iniciarBarraEscalera() {
    const barra = document.querySelector('.barra-escalera');
    const pagina = document.scrollingElement || document.documentElement;
    const control = barra.querySelector('.barra-escalera__control');
    const figura = barra.querySelector('.barra-escalera__figura');
    const lienzo = figura.getContext('2d');
    const movimientoReducido = window.matchMedia('(prefers-reduced-motion: reduce)');
    const punteroPreciso = window.matchMedia('(hover: hover) and (pointer: fine)');

    if (!lienzo || !window.PointerEvent || !control.setPointerCapture) {
        return;
    }

    const imagen = await cargarFotogramas(barra.dataset.fotogramas)
        || await cargarFotogramas(barra.dataset.fotogramasAlternativos);
    if (!imagen) return;

    const anchoOriginal = figura.width;
    const altoOriginal = figura.height;
    const columnas = imagen.naturalWidth / anchoOriginal;
    const totalFotogramas = columnas * imagen.naturalHeight / altoOriginal;
    let fotogramas = imagen;
    let recorrido = 0;
    let altoUtil = 0;
    let altoFigura = 0;
    let inicioDeBarra = 0;
    let puntoDeAgarre = 0;
    let desplazamientoPendiente = null;
    let destino = 0;
    let destinoPendiente = false;
    let posicion = 0;
    let fase = 0;
    let velocidad = 0;
    let tiempoAnterior = null;
    let actualizacionPendiente = null;
    let ultimaFaseDibujada = null;

    function ajustarLienzo(medidas) {
        const escala = window.devicePixelRatio || 1;
        const ancho = Math.min(anchoOriginal, Math.max(1, Math.round(medidas.width * escala)));
        const alto = Math.min(altoOriginal, Math.max(1, Math.round(medidas.height * escala)));
        if (ancho === figura.width && alto === figura.height) return;

        fotogramas = imagen;
        if (ancho !== anchoOriginal || alto !== altoOriginal) {
            const atlas = document.createElement('canvas');
            atlas.width = columnas * ancho;
            atlas.height = totalFotogramas / columnas * alto;
            const dibujo = atlas.getContext('2d');
            for (let i = 0; i < totalFotogramas; i++) {
                const x = i % columnas;
                const y = Math.floor(i / columnas);
                dibujo.drawImage(imagen, x * anchoOriginal, y * altoOriginal, anchoOriginal, altoOriginal,
                    x * ancho, y * alto, ancho, alto);
            }
            fotogramas = atlas;
        }

        figura.width = ancho;
        figura.height = alto;
        lienzo.globalCompositeOperation = 'lighter';
        ultimaFaseDibujada = null;
    }

    function dibujarFotograma(fotograma, opacidad) {
        const {width: ancho, height: alto} = figura;
        const x = (fotograma % columnas) * ancho;
        const y = Math.floor(fotograma / columnas) * alto;
        lienzo.globalAlpha = opacidad;
        lienzo.drawImage(fotogramas, x, y, ancho, alto, 0, 0, ancho, alto);
    }

    function dibujarFigura() {
        const fotograma = Math.floor(fase);
        const mezcla = fase - fotograma;
        lienzo.clearRect(0, 0, figura.width, figura.height);
        dibujarFotograma(fotograma, 1 - mezcla);
        if (mezcla > 0) {
            dibujarFotograma((fotograma + 1) % totalFotogramas, mezcla);
        }
        ultimaFaseDibujada = fase;
    }

    function mostrarPosicion() {
        figura.style.transform = `translateY(${posicion}px)`;
    }

    function actualizarBarra(tiempo) {
        actualizacionPendiente = null;
        if (desplazamientoPendiente !== null) {
            desplazar(desplazamientoPendiente);
            destinoPendiente = true;
        }
        if (destinoPendiente) {
            leerDestino();
            destinoPendiente = false;
        }
        const intervalo = Math.max(0, Math.min(tiempo - tiempoAnterior, 40));
        tiempoAnterior = tiempo;
        const reducirMovimiento = movimientoReducido.matches;
        const tiempoDesplazamiento = reducirMovimiento ? 30 : 32;
        const tiempoCambioDePaso = reducirMovimiento ? 30 : 45;
        const diferencia = destino - posicion;

        if (diferencia !== 0) {
            if (Math.abs(diferencia) < 0.05) {
                posicion = destino;
            } else {
                posicion += diferencia * (1 - Math.exp(-intervalo / tiempoDesplazamiento));
            }
            mostrarPosicion();
        }

        // La fase conserva su valor al detenerse o invertir el desplazamiento.
        const ritmoDesplazamiento = posicion === destino ? 0 : diferencia / tiempoDesplazamiento;
        const velocidadMaxima = reducirMovimiento ? 0.75 : 1.25;
        const velocidadObjetivo = -velocidadMaxima * Math.tanh(ritmoDesplazamiento / 0.19);
        if (reducirMovimiento && posicion === destino) {
            velocidad = 0;
        } else {
            const arrastre = Math.exp(-intervalo / tiempoCambioDePaso);
            const avance = velocidadObjetivo * intervalo
                + (velocidad - velocidadObjetivo) * tiempoCambioDePaso * (1 - arrastre);
            fase = (fase + avance / 1000 * totalFotogramas + totalFotogramas) % totalFotogramas;
            velocidad = velocidadObjetivo + (velocidad - velocidadObjetivo) * arrastre;
        }

        if (fase !== ultimaFaseDibujada) {
            dibujarFigura();
        }
        if (posicion !== destino || Math.abs(velocidad) > 0.015) {
            programarActualizacion();
        } else {
            velocidad = 0;
            tiempoAnterior = null;
        }
    }

    function programarActualizacion() {
        if (actualizacionPendiente === null) {
            if (tiempoAnterior === null) tiempoAnterior = performance.now();
            actualizacionPendiente = window.requestAnimationFrame(actualizarBarra);
        }
    }

    function leerDestino() {
        const progreso = recorrido > 0 ? Math.max(0, Math.min(1, pagina.scrollTop / recorrido)) : 0;
        destino = progreso * altoUtil;
        const porcentaje = String(Math.round(progreso * 100));
        if (control.getAttribute('aria-valuenow') !== porcentaje) {
            control.setAttribute('aria-valuenow', porcentaje);
        }
    }

    function actualizarDestino() {
        destinoPendiente = true;
        programarActualizacion();
    }

    function medirBarra() {
        const medidas = figura.getBoundingClientRect();
        recorrido = Math.max(0, pagina.scrollHeight - pagina.clientHeight);
        inicioDeBarra = barra.getBoundingClientRect().top;
        altoFigura = medidas.height;
        altoUtil = Math.max(0, barra.clientHeight - altoFigura);
        ajustarLienzo(medidas);
        actualizarDestino();
    }

    function redimensionarBarra() {
        // En escritorio, el ancho de la ventana sirve de referencia frente al zoom de página.
        const proporcion = punteroPreciso.matches && window.outerWidth ? window.innerWidth / window.outerWidth : 1;
        const escala = Math.max(0.8, Math.min(1.25, proporcion));
        document.documentElement.style.setProperty('--escala-barra', escala);
        medirBarra();
    }

    function desplazar(top) {
        desplazamientoPendiente = null;
        window.scrollTo({top: Math.max(0, Math.min(recorrido, top)), behavior: 'instant'});
    }

    function desplazarConPuntero(evento) {
        if (!altoUtil) return;
        const y = evento.clientY - inicioDeBarra;
        desplazamientoPendiente = (y - puntoDeAgarre) / altoUtil * recorrido;
        programarActualizacion();
    }

    // Suma las dos imágenes con alfa premultiplicado para no oscurecer la silueta.
    lienzo.globalCompositeOperation = 'lighter';
    document.documentElement.classList.add('con-barra-escalera');
    barra.hidden = false;
    redimensionarBarra();
    leerDestino();
    posicion = destino;
    mostrarPosicion();
    dibujarFigura();

    control.addEventListener('pointerdown', evento => {
        if (!evento.isPrimary || evento.button !== 0) return;

        const y = evento.clientY - inicioDeBarra;
        const agarroFigura = y >= posicion && y <= posicion + altoFigura;
        puntoDeAgarre = agarroFigura ? y - posicion : altoFigura / 2;
        control.focus({preventScroll: true});
        control.setPointerCapture(evento.pointerId);
        if (!agarroFigura) desplazarConPuntero(evento);
    });
    control.addEventListener('pointermove', evento => {
        if (control.hasPointerCapture(evento.pointerId)) desplazarConPuntero(evento);
    });

    control.addEventListener('keydown', evento => {
        const paso = Math.max(24, recorrido / 100);
        const posicionActual = pagina.scrollTop;
        const altoVentana = pagina.clientHeight;
        const acciones = {
            ArrowUp: posicionActual - paso,
            ArrowLeft: posicionActual - paso,
            ArrowDown: posicionActual + paso,
            ArrowRight: posicionActual + paso,
            PageUp: posicionActual - altoVentana,
            PageDown: posicionActual + altoVentana,
            Home: 0,
            End: recorrido,
        };
        if (!Object.prototype.hasOwnProperty.call(acciones, evento.key)) return;

        evento.preventDefault();
        desplazar(acciones[evento.key]);
    });
    window.addEventListener('scroll', actualizarDestino, {passive: true});
    window.addEventListener('resize', redimensionarBarra);
    if (movimientoReducido.addEventListener) {
        movimientoReducido.addEventListener('change', programarActualizacion);
    } else {
        movimientoReducido.addListener(programarActualizacion);
    }
    if (window.ResizeObserver) new ResizeObserver(medirBarra).observe(document.body);
}

iniciarBarraEscalera();
