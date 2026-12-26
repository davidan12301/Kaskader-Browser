def validate_host(get_response):
    def middleware(request):
        request.get_host()
        return get_response(request)
    return middleware
